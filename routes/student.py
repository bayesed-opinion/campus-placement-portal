import os

from flask import Blueprint, abort, current_app, g, jsonify, request
from sqlalchemy.exc import IntegrityError

from cache_keys import cached, data_changed
from clock import today
from config import MAX_RESUME_BYTES
from exports import export_status, start_export
from models import Application, Company, Drive, Student, User, db
from security import require_role
from tasks import export_student_csv
from validation import InvalidInput, email, json_body, number, text

student_bp = Blueprint("student", __name__)
student_bp.before_request(require_role("student"))


def own_profile():
    return Student.query.filter_by(user_id=g.user.id).first_or_404("Student not found.")


def open_drives():
    return (
        Drive.query.join(Company)
        .join(User, Company.user_id == User.id)
        .filter(Drive.status == "approved", Drive.deadline >= today(), User.active)
    )


@student_bp.get("/dashboard-data")
@cached("student", "dashboard")
def get_dashboard_data():
    student = own_profile()
    return jsonify(
        name=g.user.name,
        email=g.user.email,
        stats={"active_drives": open_drives().count(), "applied_jobs": len(student.my_applications)},
        profile={
            "course": student.course,
            "dept": student.department,
            "cgpa": student.cgpa,
            "skills": student.skills,
            "exp": student.experience or 0,
            "has_resume": bool(student.resume),
        },
    )


@student_bp.get("/drives")
def get_open_drives():
    return jsonify(
        [
            {
                "id": drive.id,
                "company_name": drive.company.name,
                "title": drive.title,
                "salary": drive.salary,
                "cgpa": drive.cgpa_requirement,
                "deadline": drive.deadline.isoformat(),
                "desc": drive.description,
                "exp": drive.experience_required,
                "skills": drive.skills_required,
            }
            for drive in open_drives()
        ]
    )


@student_bp.post("/apply/<int:drive_id>")
def apply_to_drive(drive_id):
    student = own_profile()
    drive = open_drives().filter(Drive.id == drive_id).first()
    if drive is None:
        abort(409, description="This drive is not open for applications.")
    if student.cgpa < drive.cgpa_requirement or (student.experience or 0) < drive.experience_required:
        abort(403, description="You do not meet the CGPA or experience requirement for this position.")
    db.session.add(Application(student_id=student.id, job_id=drive.id, status="applied"))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        abort(409, description="You have already applied for this position.")
    data_changed(company=drive.company, student=student)
    return jsonify(message="Successfully applied."), 201


@student_bp.post("/upload-resume")
def upload_resume():
    student = own_profile()
    file = request.files.get("resume")
    if file is None or not file.filename:
        raise InvalidInput("Choose a PDF to upload.")
    content = file.read(MAX_RESUME_BYTES + 1)
    if len(content) > MAX_RESUME_BYTES:
        abort(413, description="The resume must be 5 MB or smaller.")
    if not content.startswith(b"%PDF-") or b"%%EOF" not in content[-1024:]:
        raise InvalidInput("The resume must be a PDF file.")
    filename = f"resume_student_{student.id}.pdf"
    target = current_app.config["RESUME_DIR"] / filename
    partial = target.with_suffix(".part")
    partial.write_bytes(content)
    os.replace(partial, target)
    student.resume = filename
    db.session.commit()
    data_changed(student=student)
    return jsonify(message="Resume uploaded.")


@student_bp.put("/update-profile")
def update_profile():
    student, data = own_profile(), json_body()
    student.course = text(data, "course", 100)
    student.department = text(data, "dept", 100)
    student.cgpa = number(data, "cgpa", 0, 10)
    student.skills = text(data, "skills", 200)
    student.experience = number(data, "exp", 0, 60, int, default=0)
    g.user.name = text(data, "name", 100)
    g.user.email = email(data)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        abort(409, description="That email is already in use.")
    data_changed(student=student)
    return jsonify(message="Profile updated.")


@student_bp.get("/my-applications")
@cached("student", "applications")
def get_my_applications():
    return jsonify(
        [
            {
                "id": a.id,
                "job_title": a.drive.title,
                "company_name": a.drive.company.name,
                "status": a.status,
                "desc": a.drive.description,
                "salary": a.drive.salary,
                "skills": a.drive.skills_required,
                "feedback": a.feedback,
                "interview_schedule": a.interview_schedule.isoformat() if a.interview_schedule else None,
            }
            for a in own_profile().my_applications
        ]
    )


@student_bp.post("/offer-response/<int:app_id>")
def offer_response(app_id):
    student = own_profile()
    application = Application.query.filter_by(id=app_id, student_id=student.id).first_or_404(
        "Application not found."
    )
    accept = json_body().get("accept")
    if not isinstance(accept, bool):
        raise InvalidInput("Choose whether to accept the offer.")
    if application.status != "offered":
        abort(409, description="There is no open offer for this application.")
    application.status = "placed" if accept else "rejected"
    db.session.commit()
    data_changed(company=application.drive.company, student=student)
    return jsonify(message="Response recorded")


@student_bp.post("/export-csv")
def trigger_csv_export():
    return start_export(export_student_csv, own_profile().id)


@student_bp.get("/export-status/<export_id>")
def get_export_status(export_id):
    return export_status(export_id)
