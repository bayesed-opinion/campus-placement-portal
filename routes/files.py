"""Resumes and CSV exports. Both hold personal data, so access is checked on every download."""

from flask import Blueprint, abort, current_app, g, send_from_directory

from exports import own_export
from models import Application, Drive, Student, db
from security import require_role

files_bp = Blueprint("files", __name__)
files_bp.before_request(require_role("admin", "company", "student"))


def can_read_resume(student):
    if g.user.role == "admin":
        return True
    if g.user.role == "student":
        return student.user_id == g.user.id
    applied = Application.query.join(Drive).filter(
        Application.student_id == student.id, Drive.company_id == g.user.company.id
    )
    return applied.first() is not None


@files_bp.get("/resumes/<int:student_id>")
def download_resume(student_id):
    student = db.session.get(Student, student_id)
    # Same answer for "missing" and "not yours", so ids cannot be probed.
    if student is None or not student.resume or not can_read_resume(student):
        abort(404, description="Resume not found.")
    response = send_from_directory(
        current_app.config["RESUME_DIR"], student.resume, mimetype="application/pdf"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "private, no-store"
    return response


@files_bp.get("/exports/<export_id>")
def download_export(export_id):
    export = own_export(export_id)
    if export.status != "completed":
        abort(404, description="Export not found.")
    response = send_from_directory(current_app.config["EXPORT_DIR"], f"{export.id}.csv", as_attachment=True)
    response.headers["Cache-Control"] = "private, no-store"
    return response
