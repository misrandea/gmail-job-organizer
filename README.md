# Gmail Job Organizer

A small app that connects to your Gmail and helps you track **job applications**, **company responses**, and **review requests** (e.g. Glassdoor/Indeed asking for interview feedback).

## Features

- **Sync from Gmail**: Fetches sent emails (applications) and inbox emails (responses, review requests) and classifies them by keywords and sender.
- **Dashboard**: View all applications with company name, status, and last activity.
- **Per-application view**: See the email timeline and update status (Applied, Responded, Offer, Rejected).
- **Local SQLite DB**: All data is stored in `job_applications.db` in the project folder.

## Setup

### 1. Google Cloud credentials

1. Go to [Google Cloud Console](https://console.cloud.google.com/).
2. Create or select a project.
3. Enable the **Gmail API**: APIs & Services → Library → search “Gmail API” → Enable.
4. Create OAuth 2.0 credentials: APIs & Services → Credentials → Create Credentials → OAuth client ID.
   - Application type: **Desktop app**.
   - Download the JSON and save it as `credentials.json` in this project folder (same folder as `app.py`).

### 2. Install dependencies

```bash
cd gmail-job-organizer
pip install -r requirements.txt
```

### 3. Run the app

```bash
python app.py
```

Open **http://127.0.0.1:5000**. The first time you click **Sync from Gmail**, your browser will open for Google sign-in. After that, a `token.json` file is created so you don’t have to log in again.

### Command-line sync only

To only sync (no dashboard):

```bash
python run_sync.py
```

## How it works

- **Applications**: Detected from **Sent** mail using keywords like “application”, “applied”, “resume”, “cover letter”. The company is guessed from the recipient address (e.g. `jobs@company.com` → “Company”).
- **Responses**: Inbox emails with phrases like “next step”, “interview”, “schedule”, “offer”, “reject”, “thank you for applying”, etc.
- **Review requests**: Inbox emails from domains like `glassdoor.com`, `indeed.com`, or containing “review your experience”, “how was your interview”, etc.

You can change keywords and domains in `config.py`.

## Project layout

- `app.py` – Flask dashboard and sync endpoint
- `gmail_client.py` – Gmail API auth and message fetching
- `classifier.py` – Classifies emails and syncs into the DB
- `database.py` – SQLite schema and helpers
- `config.py` – Scopes, paths, keywords, label names
- `templates/` – HTML for dashboard and application detail
- `credentials.json` – (you add) OAuth client secrets
- `token.json` – (created after first login) Refresh token
- `job_applications.db` – (created on first sync) Local SQLite DB

## Security

- Keep `credentials.json` and `token.json` private; add them to `.gitignore` if you use git.
- All processing is local; only Gmail API is used to read (and optionally label) your email.
