from flask import Blueprint, abort, jsonify

from cache_keys import cached, data_changed
from models import Application, Company, Drive, Student, User, db
from security import require_role
from validation import choice, json_body

admin_bp = Blueprint("admin", __name__)
admin_bp.before_request(require_role("admin"))


@admin_bp.get("/stats")
@cached("admin", "stats")
def get_stats():
    return jsonify(
        total_students=Student.query.count(),
        total_companies=Company.query.count(),
        total_drives=Drive.query.count(),
        total_applications=Application.query.count(),
    )


@admin_bp.get("/companies")
@cached("admin", "companies")
def get_companies():
    groups = {"pending": [], "approved": [], "blacklisted": []}
    for company, user in db.session.query(Company, User).join(User, Company.user_id == User.id):
        group = "blacklisted" if not user.active else "pending" if company.status == "pending" else "approved"
        groups[group].append(
            {
                "id": company.id,
                "name": company.name,
                "username": user.username,
                "email": user.email,
                "industry": company.industry,
                "location": company.location,
                "status": company.status,
                "active": user.active,
                "drive_count": len(company.drives),
            }
        )
    return jsonify(groups)


@admin_bp.get("/drives")
@cached("admin", "drives")
def get_drives():
    groups = {"pending": [], "approved": [], "blacklisted": []}
    for drive in Drive.query:
        group = drive.status if drive.status in ("pending", "approved") else "blacklisted"
        groups[group].append(
            {
                "id": drive.id,
                "company_name": drive.company.name,
                "title": drive.title,
                "salary": drive.salary,
                "cgpa": drive.cgpa_requirement,
                "deadline": str(drive.deadline),
                "status": drive.status,
                "desc": drive.description,
                "exp": drive.experience_required,
                "skills": drive.skills_required,
            }
        )
    return jsonify(groups)


@admin_bp.get("/students")
@cached("admin", "students")
def get_students():
    students = db.session.query(Student, User).join(User, Student.user_id == User.id)
    return jsonify(
        [
            {
                "id": student.id,
                "name": user.name,
                "email": user.email,
                "course": student.course,
                "dept": student.department,
                "cgpa": student.cgpa,
                "active": user.active,
                "skills": student.skills,
                "exp": student.experience,
                "has_resume": bool(student.resume),
            }
            for student, user in students
        ]
    )


@admin_bp.get("/student/history/<int:student_id>")
def get_student_history(student_id):
    applications = Application.query.filter_by(student_id=student_id)
    return jsonify(
        [
            {
                "title": a.drive.title,
                "company": a.drive.company.name,
                "status": a.status,
                "date": str(a.date_applied),
            }
            for a in applications
        ]
    )


@admin_bp.get("/applications")
@cached("admin", "applications")
def get_all_applications():
    return jsonify(
        [
            {
                "id": a.id,
                "student": a.student.user.name,
                "company": a.drive.company.name,
                "role": a.drive.title,
                "status": a.status,
            }
            for a in Application.query
        ]
    )


@admin_bp.post("/application/cancel/<int:app_id>")
def cancel_application(app_id):
    application = db.get_or_404(Application, app_id, description="Application not found.")
    application.status = "cancelled by admin"
    db.session.commit()
    data_changed(company=application.drive.company, student=application.student)
    return jsonify(message="Application cancelled")


@admin_bp.post("/company/action/<int:company_id>")
def company_action(company_id):
    company = db.get_or_404(Company, company_id, description="Company not found.")
    action = choice(json_body(), "action", {"approve", "reject", "blacklist", "activate"})
    user = company.user
    if action in ("approve", "activate"):
        company.status = "approved"
        user.active = True
    elif action == "blacklist":
        user.active = False
    elif company.status != "pending":
        abort(409, description="Only a pending company can be rejected. Blacklist it instead.")
    else:
        db.session.delete(company)
        db.session.delete(user)
    db.session.commit()
    data_changed(company=None if action == "reject" else company, all_students=True)
    return jsonify(message="Success")


@admin_bp.post("/drive/action/<int:drive_id>")
def admin_drive_action(drive_id):
    drive = db.get_or_404(Drive, drive_id, description="Drive not found.")
    action = choice(json_body(), "action", {"approve", "reject", "blacklist"})
    company = drive.company
    if action == "approve":
        drive.status = "approved"
    elif action == "blacklist":
        drive.status = "closed"
    elif drive.status != "pending":
        abort(409, description="Only a pending drive can be rejected. Close it instead.")
    else:
        db.session.delete(drive)
    db.session.commit()
    data_changed(company=company, all_students=True)
    return jsonify(message="Success")


@admin_bp.post("/student/action/<int:student_id>")
def student_action(student_id):
    student = db.get_or_404(Student, student_id, description="Student not found.")
    student.user.active = choice(json_body(), "action", {"activate", "blacklist"}) == "activate"
    db.session.commit()
    data_changed(student=student)
    return jsonify(message="Success")
