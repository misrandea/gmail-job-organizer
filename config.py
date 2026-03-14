"""Configuration for Gmail Job Organizer."""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Gmail API - OAuth scopes (read + modify labels so we can add labels to organize)
SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.modify",  # for adding labels
]

# Paths for credentials (put your credentials.json in project root)
CREDENTIALS_FILE = os.path.join(BASE_DIR, "credentials.json")
TOKEN_FILE = os.path.join(BASE_DIR, "token.json")

# SQLite database
DATABASE_PATH = os.path.join(BASE_DIR, "job_applications.db")

# Optional: Gmail label names to create/use for organization
LABEL_APPLIED = "Job Applications/Applied"
LABEL_RESPONSE = "Job Applications/Response"
LABEL_REVIEW_REQUEST = "Job Applications/Review Request"

# Keywords to detect job-related emails (subject or snippet)
APPLICATION_KEYWORDS = [
    "application",
    "applied",
    "job application",
    "position",
    "role",
    "resume",
    "cover letter",
]
RESPONSE_KEYWORDS = [
    "next step",
    "interview",
    "schedule",
    "thank you for applying",
    "moving forward",
    "reject",
    "unfortunately",
    "offer",
    "we'd like to",
    "next steps",
]
REVIEW_REQUEST_KEYWORDS = [
    "review your experience",
    "how was your interview",
    "share your experience",
    "interview feedback",
    "glassdoor",
    "indeed review",
    "rate your interview",
]

# Domains commonly used for review requests (Glassdoor, Indeed, etc.)
REVIEW_REQUEST_DOMAINS = [
    "glassdoor.com",
    "indeed.com",
    "linkedin.com",
    "teamblind.com",
]
