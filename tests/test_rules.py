import io
from datetime import timedelta

import pytest

from clock import today
from config import MAX_RESUME_BYTES
from extensions import mail
from models import Application, Drive, User, db
from tasks import plain_cell, send_daily_reminders
from tests.conftest import PDF

STUDENT = {
    "name": "Chitra",
    "email": "chitra@example.com",
    "username": "chitra",
    "password": "long enough",
    "course": "BS",
    "department": "DS",
    "graduation_year": 2027,
    "cgpa": 8.5,
    "skills": "SQL",
}


def change_drive(app, drive_id, **changes):
    with app.app_context():
        for name, value in changes.items():
            setattr(db.session.get(Drive, drive_id), name, value)
        db.session.commit()


def test_registration(client):
    assert client.post("/auth/register/student", json=STUDENT).status_code == 201
    assert client.post("/auth/register/student", json=STUDENT).status_code == 409
    same_email = STUDENT | {"username": "someone-else"}
    assert client.post("/auth/register/student", json=same_email).status_code == 409


@pytest.mark.parametrize(
    "changes",
    [
        {"password": None},
        {"password": "short"},
        {"email": "not-an-email"},
        {"cgpa": "high"},
        {"cgpa": 11},
        {"cgpa": "nan"},
        {"graduation_year": 2027.5},
        {"name": " "},
        {"skills": "x" * 201},
    ],
)
def test_registration_rejects_bad_input(client, changes):
    response = client.post("/auth/register/student", json=STUDENT | changes)
    assert response.status_code == 400
    assert response.json["message"]


def test_registration_needs_a_json_object(client):
    assert client.post("/auth/register/student", data="x").status_code == 400
    assert client.post("/auth/login", json=["asha"]).status_code == 400


def test_new_company_waits_for_approval(client, people):
    company = {
        "name": "Nova",
        "email": "nova@example.com",
        "username": "nova",
        "password": "long enough",
        "industry": "IT",
        "location": "Pune",
    }
    assert client.post("/auth/register/company", json=company).status_code == 201
    assert client.post("/auth/login", json=company).status_code == 403
    pending = client.get("/admin/companies", headers=people.headers.admin).json["pending"]
    url = f"/admin/company/action/{pending[0]['id']}"
    assert client.post(url, json={"action": "approve"}, headers=people.headers.admin).status_code == 200
    assert client.post("/auth/login", json=company).status_code == 200


def test_applying_twice(client, people, application):
    response = client.post(f"/student/apply/{people.ids.acme_drive}", headers=people.headers.asha)
    assert response.status_code == 409


def test_database_blocks_duplicate_applications(app, people, application):
    from sqlalchemy.exc import IntegrityError

    with app.app_context(), pytest.raises(IntegrityError):
        db.session.add(Application(student_id=people.ids.asha, job_id=people.ids.acme_drive))
        db.session.commit()


@pytest.mark.parametrize(
    "changes, expected",
    [
        ({"deadline": today()}, 201),
        ({"deadline": today() - timedelta(days=1)}, 409),
        ({"status": "pending"}, 409),
        ({"status": "closed"}, 409),
        ({"cgpa_requirement": 9.5}, 403),
        ({"experience_required": 2}, 403),
    ],
)
def test_who_can_apply(app, client, people, changes, expected):
    change_drive(app, people.ids.acme_drive, **changes)
    response = client.post(f"/student/apply/{people.ids.acme_drive}", headers=people.headers.asha)
    assert response.status_code == expected
    listed = [d["id"] for d in client.get("/student/drives", headers=people.headers.asha).json]
    assert (people.ids.acme_drive in listed) == (expected != 409)


@pytest.mark.parametrize(
    "content, expected",
    [
        (PDF, 200),
        (b"<html>not a pdf</html>", 400),
        (b"%PDF-1.4 cut short", 400),
        (b"%PDF-1.4" + b"0" * MAX_RESUME_BYTES + b"%%EOF", 413),
    ],
)
def test_resume_upload(client, people, content, expected):
    upload = {"resume": (io.BytesIO(content), "cv.pdf")}
    response = client.post("/student/upload-resume", data=upload, headers=people.headers.asha)
    assert response.status_code == expected


def test_from_application_to_offer(client, people, application):
    acme, asha = people.headers.acme, people.headers.asha
    action = f"/company/application/action/{application}"
    answer = f"/student/offer-response/{application}"

    def status():
        return client.get("/student/my-applications", headers=asha).json[0]["status"]

    assert client.post(action, json={"status": "offered"}, headers=acme).status_code == 409
    assert client.post(action, json={"status": "placed"}, headers=acme).status_code == 400
    assert client.post(answer, json={"accept": True}, headers=asha).status_code == 409
    assert client.post(action, json={"status": "shortlisted"}, headers=acme).status_code == 200
    assert status() == "shortlisted"
    assert client.post(action, json={"status": "interview"}, headers=acme).status_code == 400
    interview = {"status": "interview", "schedule": today().isoformat()}
    assert client.post(action, json=interview, headers=acme).status_code == 200
    assert client.post(action, json={"status": "offered"}, headers=acme).status_code == 200
    assert client.post(answer, json={"accept": "yes"}, headers=asha).status_code == 400
    assert client.post(answer, json={"accept": True}, headers=asha).status_code == 200
    assert status() == "placed"
    assert client.get("/company/dashboard-data", headers=acme).json["stats"]["placed"] == 1


def test_create_drive(client, people):
    drive = {
        "title": "Engineer",
        "salary": "12",
        "cgpa_requirement": "7.5",
        "experience": 0,
        "skills": "Python",
        "deadline": today().isoformat(),
    }
    acme = people.headers.acme
    assert client.post("/company/create-drive", json=drive, headers=acme).status_code == 201
    assert len(client.get("/company/my-drives", headers=acme).json) == 2
    late = drive | {"deadline": (today() - timedelta(days=1)).isoformat()}
    assert client.post("/company/create-drive", json=late, headers=acme).status_code == 400
    assert (
        client.post("/company/create-drive", json=drive | {"deadline": "soon"}, headers=acme).status_code
        == 400
    )


def test_profile_update(client, people):
    profile = {
        "name": "Asha",
        "email": "bela@example.com",
        "course": "BS",
        "dept": "DS",
        "cgpa": 9,
        "skills": "R",
    }
    asha = people.headers.asha
    assert client.put("/student/update-profile", json=profile, headers=asha).status_code == 409
    profile["email"] = "new@example.com"
    assert client.put("/student/update-profile", json=profile, headers=asha).status_code == 200
    assert client.get("/student/dashboard-data", headers=asha).json["email"] == "new@example.com"


def test_reminders_go_to_active_students_who_have_not_applied(app, people, application):
    with app.app_context():
        with mail.record_messages() as sent:
            send_daily_reminders()
        assert sorted((m.recipients[0], m.subject) for m in sent) == [
            ("asha@example.com", "Reminder: zeta analyst deadline"),
            ("bela@example.com", "Reminder: acme analyst deadline"),
            ("bela@example.com", "Reminder: zeta analyst deadline"),
        ]


def test_formulas_are_not_exported():
    assert plain_cell("=1+1") == "'=1+1"
    assert plain_cell("Asha") == "Asha"


def test_create_admin_command(app, client):
    run = app.test_cli_runner().invoke
    args = ["create-admin", "--username", "root", "--email", "root@example.com", "--password"]
    assert run(args=[*args, "short"]).exit_code != 0
    assert run(args=[*args, "long enough"]).exit_code == 0
    assert run(args=[*args, "long enough"]).exit_code != 0
    with app.app_context():
        assert User.query.filter_by(role="admin").count() == 1
    assert (
        client.post("/auth/login", json={"username": "root", "password": "long enough"}).json["role"]
        == "admin"
    )
