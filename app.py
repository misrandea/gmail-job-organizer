"""Flask dashboard for Gmail Job Organizer."""
from flask import Flask, render_template, request, redirect, url_for, jsonify

import config
from database import (
    init_db,
    get_all_applications,
    get_application_events,
    update_application_status,
)
from classifier import sync_emails_to_db

app = Flask(__name__)


@app.route("/")
def index():
    init_db()
    applications = get_all_applications()
    # Group by status for summary
    by_status = {}
    for a in applications:
        s = a.get("status") or "applied"
        by_status[s] = by_status.get(s, 0) + 1
    return render_template(
        "index.html",
        applications=applications,
        by_status=by_status,
    )


@app.route("/sync", methods=["POST"])
def sync():
    """Sync Gmail and update local DB."""
    try:
        stats = sync_emails_to_db()
        return redirect(url_for("index"))
    except FileNotFoundError as e:
        return str(e), 400
    except Exception as e:
        return str(e), 500


@app.route("/application/<int:app_id>")
def application_detail(app_id):
    init_db()
    applications = get_all_applications()
    application = next((a for a in applications if a["id"] == app_id), None)
    if not application:
        return "Not found", 404
    events = get_application_events(app_id)
    return render_template("detail.html", application=application, events=events)


@app.route("/application/<int:app_id>/status", methods=["POST"])
def set_status(app_id):
    status = request.form.get("status") or request.json.get("status")
    notes = request.form.get("notes") or (request.json.get("notes") if request.is_json else None)
    if not status:
        return jsonify({"error": "status required"}), 400
    update_application_status(app_id, status, notes=notes)
    if request.is_json:
        return jsonify({"ok": True})
    return redirect(url_for("application_detail", app_id=app_id))


if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5001)
