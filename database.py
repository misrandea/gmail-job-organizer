"""SQLite storage for job applications tracking."""
import sqlite3
from datetime import datetime
from contextlib import contextmanager

import config


@contextmanager
def get_db():
    conn = sqlite3.connect(config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    """Create tables if they don't exist."""
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_name TEXT NOT NULL,
                company_domain TEXT,
                status TEXT NOT NULL DEFAULT 'applied',
                applied_date TEXT,
                last_activity_date TEXT,
                source_email_id TEXT,
                notes TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS email_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                application_id INTEGER,
                email_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                subject TEXT,
                from_address TEXT,
                occurred_at TEXT,
                snippet TEXT,
                job_title TEXT,
                FOREIGN KEY (application_id) REFERENCES applications(id)
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_company ON applications(company_name)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_status ON applications(status)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_events_app ON email_events(application_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_events_email ON email_events(email_id)")
    # Run migration in a separate connection so the first transaction is committed
    _add_job_title_column()


def _add_job_title_column():
    """Add job_title to email_events if missing (migration for existing DBs)."""
    try:
        with get_db() as conn:
            cur = conn.execute("PRAGMA table_info(email_events)")
            columns = [row[1] for row in cur.fetchall()]
            if "job_title" not in columns:
                conn.execute("ALTER TABLE email_events ADD COLUMN job_title TEXT")
    except sqlite3.OperationalError as e:
        # Column already exists or table missing; ignore
        if "duplicate column" not in str(e).lower() and "no such table" not in str(e).lower():
            raise


def _now():
    return datetime.utcnow().isoformat() + "Z"


def upsert_application(company_name, company_domain=None, status="applied", applied_date=None,
                       source_email_id=None, notes=None):
    """Insert or update an application. Returns application id."""
    now = _now()
    applied_date = applied_date or now
    with get_db() as conn:
        cur = conn.execute(
            "SELECT id FROM applications WHERE company_name = ?", (company_name,)
        )
        row = cur.fetchone()
        if row:
            conn.execute(
                """UPDATE applications SET status = ?, last_activity_date = ?,
                   updated_at = ?, company_domain = COALESCE(?, company_domain),
                   notes = COALESCE(?, notes) WHERE id = ?""",
                (status, applied_date, now, company_domain, notes, row["id"]),
            )
            return row["id"]
        conn.execute(
            """INSERT INTO applications (company_name, company_domain, status, applied_date,
               last_activity_date, source_email_id, notes, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (company_name, company_domain, status, applied_date, applied_date,
             source_email_id, notes, now, now),
        )
        return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def add_email_event(application_id, email_id, event_type, subject=None, from_address=None,
                    occurred_at=None, snippet=None, job_title=None):
    """Record an email event (application_sent, response, review_request)."""
    with get_db() as conn:
        cur = conn.execute("SELECT id FROM email_events WHERE email_id = ?", (email_id,))
        if cur.fetchone():
            return
        conn.execute(
            """INSERT INTO email_events (application_id, email_id, event_type, subject,
               from_address, occurred_at, snippet, job_title) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (application_id, email_id, event_type, subject, from_address, occurred_at, snippet, job_title),
        )


def _get_all_applications_query(conn):
    # Note: SQLite 3.45 does not support DISTINCT with a custom separator
    # for group_concat, so we drop DISTINCT and accept duplicates.
    return conn.execute(
        """SELECT a.*,
            (SELECT event_type FROM email_events e WHERE e.application_id = a.id
             ORDER BY e.occurred_at DESC LIMIT 1) AS last_event_type,
            (SELECT COUNT(*) FROM email_events e WHERE e.application_id = a.id AND e.event_type = 'response') AS response_count,
            (SELECT COUNT(*) FROM email_events e WHERE e.application_id = a.id AND e.event_type = 'application_sent') AS position_count,
            (SELECT group_concat(COALESCE(e.job_title, e.subject), ' | ')
             FROM email_events e WHERE e.application_id = a.id AND e.event_type = 'application_sent') AS job_titles
           FROM applications a ORDER BY a.last_activity_date DESC"""
    ).fetchall()


def get_all_applications():
    """Return all applications with position count, job titles, and response count."""
    try:
        with get_db() as conn:
            rows = _get_all_applications_query(conn)
        return [dict(r) for r in rows]
    except sqlite3.OperationalError as e:
        if "job_title" not in str(e) and "no such column" not in str(e).lower():
            raise
        # Old DB without job_title; run migration and retry with fresh connection
        _add_job_title_column()
        with get_db() as conn:
            rows = _get_all_applications_query(conn)
        return [dict(r) for r in rows]


def get_application_events(application_id):
    """Return all email events for an application."""
    with get_db() as conn:
        rows = conn.execute(
            """SELECT * FROM email_events WHERE application_id = ?
               ORDER BY occurred_at DESC""",
            (application_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def update_application_status(application_id, status, notes=None):
    """Update status (e.g. applied, responded, offer, rejected)."""
    now = _now()
    with get_db() as conn:
        if notes is not None:
            conn.execute(
                "UPDATE applications SET status = ?, updated_at = ?, notes = ? WHERE id = ?",
                (status, now, notes, application_id),
            )
        else:
            conn.execute(
                "UPDATE applications SET status = ?, updated_at = ? WHERE id = ?",
                (status, now, application_id),
            )
