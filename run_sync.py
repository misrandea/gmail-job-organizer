#!/usr/bin/env python3
"""One-off sync: fetch job emails from Gmail and update local DB. Run from project root."""
from classifier import sync_emails_to_db

if __name__ == "__main__":
    try:
        stats = sync_emails_to_db()
        print("Sync done:", stats)
    except FileNotFoundError as e:
        print("Error:", e)
        print("Add credentials.json from Google Cloud Console (Gmail API, OAuth 2.0 Desktop).")
    except Exception as e:
        print("Error:", e)
        raise
