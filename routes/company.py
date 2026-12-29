from flask import Blueprint, abort, g, jsonify

from cache_keys import cached, data_changed
from clock import today
from exports import export_status, start_export
from models import Application, Company, Drive, db
from security import require_role
from tasks import export_company_csv
from validation import InvalidInput, choice, day, json_body, number, text

# What a company may do next with an application. "placed" is set by the student accepting an offer.
NEXT_STATUS = {
    "applied": {"shortlisted", "rejected"},
    "shortlisted": {"interview", "rejected"},
    "interview": {"interview", "offered", "rejected"},
    "offered": {"rejected"},
}

company_bp = Blueprint("company", __name__)
company_bp.before_request(require_role("company"))


def own_company():
    return Company.query.filter_by(user_id=g.user.id).first_or_404("Company not found.")


def own_drive(drive_id):
    return Drive.query.filter_by(id=drive_id, company_id=own_company().id).first_or_404("Drive not found.")


def received_applications(company):
    return Application.query.join(Drive).filter(Drive.company_id == company.id)


@company_bp.get("/dashboard-data")
@cached("company", "dashboard")
def get_dashboard_data():
    company = own_company()
    applications = received_applications(company)
    return jsonify(
        name=company.name,
        status=company.status,
        stats={
            "job_postings": len(company.drives),
            "applications": applications.count(),
            "shortlisted": applications.filter(Application.status == "shortlisted").count(),
            "placed": applications.filter(Application.status == "placed").count(),
        },
    )


@company_bp.post("/create-drive")
def create_drive():
    company, data = own_company(), json_body()
    deadline = day(data, "deadline")
    if deadline < today():
        raise InvalidInput("The deadline cannot be in the past.")
    db.session.add(
        Drive(
            company_id=company.id,
            title=text(data, "title", 100),
            salary=number(data, "salary", 0, 100_000_000, int),
            cgpa_requirement=number(data, "cgpa_requirement", 0, 10),
            experience_required=number(data, "experience", 0, 60, int, default=0),
            skills_required=text(data, "skills", 200),
            deadline=deadline,
            description=text(data, "description", 5000, required=False),
            status="pending",
        )
    )
    db.session.commit()
    data_changed(company=company)
    return jsonify(message="Drive posted. It will open once an admin approves it."), 201


@company_bp.get("/my-drives")
@cached("company", "drives")
def get_my_drives():
    return jsonify(
        [
            {
                "id": drive.id,
                "title": drive.title,
                "status": drive.status,
                "deadline": drive.deadline.isoformat(),
                "applicants_count": len(drive.all_applications),
            }
            for drive in own_company().drives
        ]
    )


@company_bp.get("/drive-applicants/<int:drive_id>")
def get_drive_applicants(drive_id):
    return jsonify(
        [
            {
                "id": a.id,
                "student_id": a.student_id,
                "name": a.student.user.name,
                "email": a.student.user.email,
                "cgpa": a.student.cgpa,
                "exp": a.student.experience,
                "skills": a.student.skills,
                "has_resume": bool(a.student.resume),
                "status": a.status,
                "interview_schedule": a.interview_schedule.isoformat() if a.interview_schedule else None,
            }
            for a in own_drive(drive_id).all_applications
        ]
    )


@company_bp.post("/application/action/<int:app_id>")
def application_action(app_id):
    company = own_company()
    application = (
        received_applications(company).filter(Application.id == app_id).first_or_404("Application not found.")
    )
    data = json_body()
    status = choice(data, "status", {"shortlisted", "interview", "offered", "rejected"})
    if status not in NEXT_STATUS.get(application.status, set()):
        abort(409, description=f"An application that is {application.status} cannot be changed to {status}.")
    application.interview_schedule = day(data, "schedule") if status == "interview" else None
    if "feedback" in data:
        application.feedback = text(data, "feedback", 2000, required=False)
    application.status = status
    db.session.commit()
    data_changed(company=company, student=application.student)
    return jsonify(message="Status updated")


@company_bp.post("/drive/close/<int:drive_id>")
def close_drive(drive_id):
    drive = own_drive(drive_id)
    drive.status = "closed"
    db.session.commit()
    data_changed(company=drive.company, all_students=True)
    return jsonify(message="Drive closed")


@company_bp.post("/export-csv")
def trigger_company_export():
    return start_export(export_company_csv, own_company().id)


@company_bp.get("/export-status/<export_id>")
def get_company_export_status(export_id):
    return export_status(export_id)
