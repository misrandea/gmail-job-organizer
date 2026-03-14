"""Gmail API client for reading and organizing job-related emails."""
import os
import base64
from email.utils import parsedate_to_datetime

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

import config


def get_credentials():
    """Load or create OAuth2 credentials."""
    creds = None
    if os.path.exists(config.TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(config.TOKEN_FILE, config.SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(config.CREDENTIALS_FILE):
                raise FileNotFoundError(
                    f"Missing {config.CREDENTIALS_FILE}. "
                    "Download from Google Cloud Console (Gmail API, OAuth 2.0 Desktop app)."
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                config.CREDENTIALS_FILE, config.SCOPES
            )
            creds = flow.run_local_server(port=0)
        with open(config.TOKEN_FILE, "w") as f:
            f.write(creds.to_json())
    return creds


def get_service():
    """Build Gmail API service."""
    creds = get_credentials()
    return build("gmail", "v1", credentials=creds)


def list_labels(service):
    """Return list of label id -> name."""
    results = service.users().labels().list(userId="me").execute()
    return {lb["id"]: lb["name"] for lb in results.get("labels", [])}


def ensure_label(service, name):
    """Get or create a label by name. Returns label id."""
    labels = list_labels(service)
    for lid, lname in labels.items():
        if lname == name:
            return lid
    # Create (Gmail supports nested labels with /)
    body = {"name": name}
    created = service.users().labels().create(userId="me", body=body).execute()
    return created["id"]


def list_messages(service, query="", label_ids=None, max_results=100, page_token=None):
    """List message IDs and minimal metadata matching query/labels (one page)."""
    params = {"userId": "me", "maxResults": min(max_results, 500)}
    if query:
        params["q"] = query
    if label_ids:
        params["labelIds"] = label_ids
    if page_token:
        params["pageToken"] = page_token
    results = service.users().messages().list(**params).execute()
    return results.get("messages", []), results.get("nextPageToken")


def list_all_messages(service, query="", label_ids=None, max_results_per_page=100):
    """Fetch all message IDs matching query/labels by paginating through results."""
    all_messages = []
    page_token = None
    while True:
        messages, page_token = list_messages(
            service, query=query, label_ids=label_ids,
            max_results=max_results_per_page, page_token=page_token,
        )
        all_messages.extend(messages)
        if not page_token or not messages:
            break
    return all_messages


def get_message(service, msg_id):
    """Fetch full message with payload (headers, body)."""
    msg = service.users().messages().get(userId="me", id=msg_id).execute()
    return msg


def get_message_details(msg):
    """Extract subject, from, date, snippet, and body text from API message."""
    payload = msg.get("payload", {})
    headers = {h["name"].lower(): h["value"] for h in payload.get("headers", [])}
    subject = headers.get("subject", "")
    from_ = headers.get("from", "")
    to_ = headers.get("to", "")
    date_str = headers.get("date", "")
    snippet = msg.get("snippet", "")
    try:
        date = parsedate_to_datetime(date_str) if date_str else None
    except Exception:
        date = None

    body = ""
    if "parts" in payload:
        for part in payload["parts"]:
            if part.get("mimeType") == "text/plain" and "data" in part.get("body", {}):
                body += base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="replace")
            elif part.get("mimeType") == "text/html" and "data" in part.get("body", {}):
                # strip tags roughly for keyword search
                raw = base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="replace")
                import re
                body += re.sub(r"<[^>]+>", " ", raw)
    elif "body" in payload and "data" in payload["body"]:
        body = base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="replace")

    return {
        "id": msg["id"],
        "thread_id": msg.get("threadId", ""),
        "subject": subject,
        "from": from_,
        "to": to_,
        "date": date,
        "snippet": snippet,
        "body": body,
        "label_ids": msg.get("labelIds", []),
    }


def add_label_to_message(service, msg_id, label_id):
    """Add a label to a message."""
    service.users().messages().modify(
        userId="me", id=msg_id, body={"addLabelIds": [label_id]}
    ).execute()


def search_job_emails(service, max_per_query=50):
    """Search sent (applications) and inbox for job-related emails (one page each)."""
    sent, _ = list_messages(
        service,
        query="application OR applied OR resume OR \"cover letter\" OR interview",
        label_ids=["SENT"],
        max_results=max_per_query,
    )
    inbox, _ = list_messages(
        service,
        query="interview OR application OR \"next step\" OR offer OR reject OR review OR glassdoor OR indeed",
        label_ids=["INBOX"],
        max_results=max_per_query,
    )
    return {"sent": sent, "inbox": inbox}
