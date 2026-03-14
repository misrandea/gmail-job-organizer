"""Classify job-related emails into: application_sent, response, review_request."""
import re

import config
from gmail_client import get_service, list_all_messages, get_message, get_message_details


def _extract_domain(email_address):
    """Parse domain from 'Name <user@domain.com>' or 'user@domain.com'."""
    match = re.search(r"@([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", email_address)
    return match.group(1).lower() if match else ""


def _company_from_domain(domain):
    """Turn domain into a company name (e.g. jobs.company.com -> Company)."""
    if not domain:
        return "Unknown"
    # Remove common prefixes
    for prefix in ("jobs.", "careers.", "recruiting.", "mail.", "email.", "noreply.", "no-reply."):
        if domain.startswith(prefix):
            domain = domain[len(prefix):]
    # Take first part of domain and title-case
    parts = domain.split(".")
    if parts:
        return parts[0].replace("-", " ").title()
    return domain


def _matches_keywords(text, keywords):
    text = (text or "").lower()
    return any(kw.lower() in text for kw in keywords)


def is_review_request(details):
    """Check if email is a review request (e.g. Glassdoor, Indeed)."""
    domain = _extract_domain(details.get("from", ""))
    if any(d in domain for d in config.REVIEW_REQUEST_DOMAINS):
        return True
    combined = " ".join([
        details.get("subject", ""),
        details.get("snippet", ""),
        details.get("body", "")[:2000],
    ])
    return _matches_keywords(combined, config.REVIEW_REQUEST_KEYWORDS)


def is_response(details):
    """Check if email looks like a company response (interview, reject, offer, etc.)."""
    combined = " ".join([
        details.get("subject", ""),
        details.get("snippet", ""),
        details.get("body", "")[:2000],
    ])
    return _matches_keywords(combined, config.RESPONSE_KEYWORDS)


def classify_message(details, from_sent=False):
    """
    Classify as 'application_sent', 'response', or 'review_request'.
    from_sent=True means the message was from SENT folder (your application).
    """
    if from_sent:
        return "application_sent"
    if is_review_request(details):
        return "review_request"
    if is_response(details):
        return "response"
    return None


def _extract_job_title(subject):
    """Derive a short job title from email subject (for application_sent)."""
    if not subject:
        return None
    # Strip common prefixes (case-insensitive)
    s = subject.strip()
    for prefix in ("Re:", "RE:", "Fwd:", "FWD:", "Fw:", "FW:", "Application for ", "Application: "):
        if s.upper().startswith(prefix.upper()):
            s = s[len(prefix):].strip()
    # Truncate to a reasonable length for display
    if len(s) > 120:
        s = s[:117] + "..."
    return s or None


def sync_emails_to_db():
    """
    Fetch all job-related emails from Gmail (paginated), classify them, and sync to SQLite.
    Returns summary counts.
    """
    from database import (
        init_db,
        upsert_application,
        add_email_event,
    )

    init_db()
    service = get_service()

    # Broader Gmail search so we don't miss applications with different wording
    sent_query = (
        'application OR applied OR resume OR "cover letter" OR position OR role OR '
        'job OR submission OR submitted OR applying OR candidate OR opportunity OR hire'
    )
    inbox_query = (
        'interview OR application OR "next step" OR offer OR reject OR review OR '
        'glassdoor OR indeed OR schedule OR "thank you for applying"'
    )

    # Fetch ALL matching messages (paginated)
    sent_list = list_all_messages(
        service,
        query=sent_query,
        label_ids=["SENT"],
        max_results_per_page=100,
    )
    inbox_list = list_all_messages(
        service,
        query=inbox_query,
        label_ids=["INBOX"],
        max_results_per_page=100,
    )

    seen_email_ids = set()
    stats = {"applications": 0, "responses": 0, "review_requests": 0}

    def process(msg_ref, from_sent):
        nonlocal stats
        msg_id = msg_ref["id"]
        if msg_id in seen_email_ids:
            return
        seen_email_ids.add(msg_id)
        try:
            msg = get_message(service, msg_id)
            details = get_message_details(msg)
        except Exception:
            return
        event_type = classify_message(details, from_sent=from_sent)
        if not event_type:
            return
        if event_type == "application_sent":
            stats["applications"] += 1
        elif event_type == "response":
            stats["responses"] += 1
        else:
            stats["review_requests"] += 1

        # For sent emails, company is the recipient; for inbox, the sender
        sender_or_recipient = details.get("to") if from_sent else details.get("from")
        domain = _extract_domain(sender_or_recipient or "")
        company = _company_from_domain(domain)
        if not company or company == "Unknown":
            # Try to get company from subject (e.g. "Re: Application at Acme Corp")
            subj = details.get("subject", "")
            for pat in [r"(?:at|@)\s*([A-Za-z0-9\s&]+?)(?:\s+-|\s*$|,)",
                        r"([A-Za-z0-9\s&]+)\s*-\s*(?:Application|Position|Role)"]:
                m = re.search(pat, subj)
                if m:
                    company = m.group(1).strip() or company
                    break
        if company == "Unknown":
            company = details.get("from", "Unknown")[:50]

        date_str = details.get("date")
        occurred_at = date_str.isoformat() if hasattr(date_str, "isoformat") else (str(date_str) if date_str else None)
        app_id = upsert_application(
            company_name=company,
            company_domain=domain or None,
            status="responded" if event_type == "response" else "applied",
            applied_date=occurred_at,
            source_email_id=msg_id if event_type == "application_sent" else None,
        )
        job_title = _extract_job_title(details.get("subject")) if event_type == "application_sent" else None
        add_email_event(
            application_id=app_id,
            email_id=msg_id,
            event_type=event_type,
            subject=details.get("subject"),
            from_address=details.get("from"),
            occurred_at=occurred_at,
            snippet=details.get("snippet"),
            job_title=job_title,
        )

    for ref in sent_list:
        process(ref, from_sent=True)
    for ref in inbox_list:
        process(ref, from_sent=False)

    return stats
