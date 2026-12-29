import csv
import logging

from celery import shared_task
from flask import current_app
from flask_mail import Message

from clock import today
from extensions import mail
from models import Application, Drive, Export, Student, User, db

log = logging.getLogger(__name__)


def plain_cell(value):
    """Stop spreadsheet programs from running text such as "=1+1" as a formula."""
    text = str(value)
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def write_export(export_id, header, make_rows):
    export = db.session.get(Export, export_id)
    path = current_app.config["EXPORT_DIR"] / f"{export.id}.csv"
    try:
        with open(path, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)
            writer.writerow(header)
            writer.writerows([plain_cell(value) for value in row] for row in make_rows())
        export.status = "completed"
    except Exception:
        log.exception("Export %s failed", export_id)
        path.unlink(missing_ok=True)
        export.status = "failed"
    db.session.commit()


@shared_task
def export_student_csv(export_id, student_id):
    def rows():
        for a in Application.query.filter_by(student_id=student_id):
            yield a.student_id, a.drive.company.name, a.drive.title, a.status

    write_export(export_id, ["Student ID", "Company Name", "Drive Title", "Application Status"], rows)


@shared_task
def export_company_csv(export_id, company_id):
    def rows():
        for a in Application.query.join(Drive).filter(Drive.company_id == company_id):
            yield a.drive.title, a.student.user.name, a.student.user.email, a.status, a.date_applied

    write_export(export_id, ["Drive Title", "Student Name", "Student Email", "Status", "Date Applied"], rows)


def send(message):
    try:
        mail.send(message)
    except Exception:
        # One bad address should not stop the remaining reminders.
        log.exception("Could not send %r", message.subject)


@shared_task
def send_daily_reminders():
    students = Student.query.join(User).filter(User.active).all()
    for drive in Drive.query.filter(Drive.deadline >= today(), Drive.status == "approved"):
        applied = {a.student_id for a in drive.all_applications}
        for student in students:
            eligible = (
                student.cgpa >= drive.cgpa_requirement
                and (student.experience or 0) >= drive.experience_required
            )
            if student.id in applied or not eligible:
                continue
            send(
                Message(
                    f"Reminder: {drive.title} deadline",
                    recipients=[student.user.email],
                    body=f"Hi {student.user.name},\n\n{drive.company.name} is accepting applications for "
                    f"{drive.title} until {drive.deadline}.\n",
                )
            )

    interviews = Application.query.filter(
        Application.status == "interview", Application.interview_schedule >= today()
    )
    for a in interviews:
        send(
            Message(
                "Interview reminder",
                recipients=[a.student.user.email],
                body=f"Hi {a.student.user.name},\n\nYour interview for {a.drive.title} at "
                f"{a.drive.company.name} is on {a.interview_schedule}.\n",
            )
        )


@shared_task
def send_monthly_report():
    admin = User.query.filter_by(role="admin").first()
    if admin is None:
        return
    mail.send(
        Message(
            "Monthly placement report",
            recipients=[admin.email],
            html=f"""
            <h1>Placement report: {today():%B %Y}</h1>
            <ul>
                <li>Drives: {Drive.query.count()}</li>
                <li>Applications: {Application.query.count()}</li>
                <li>Students placed: {Application.query.filter_by(status="placed").count()}</li>
            </ul>
            """,
        )
    )
