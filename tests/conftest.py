from datetime import timedelta
from types import SimpleNamespace

import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from clock import today
from models import Company, Drive, Student, User, db
from security import issue_token

PASSWORD = "correct horse"
PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


@pytest.fixture
def app(tmp_path):
    return create_app(
        {
            "SECRET_KEY": "test-secret-that-is-long-enough-to-use",
            "DATA_DIR": tmp_path,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
            "REDIS_URL": None,
            "MAIL_SUPPRESS_SEND": True,
            "MAIL_DEFAULT_SENDER": "portal@example.com",
            "TESTING": True,
        }
    )


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def people(app):
    """Two students, two companies and an admin, with one open drive for each company."""
    with app.app_context():
        password = generate_password_hash(PASSWORD, method="pbkdf2:sha256:1")

        def user(name, role):
            row = User(name=name, username=name, email=f"{name}@example.com", password=password, role=role)
            db.session.add(row)
            db.session.flush()
            return row

        users = {"admin": user("admin", "admin")}
        ids = {}
        for name in ("asha", "bela"):
            users[name] = user(name, "student")
            row = Student(
                user_id=users[name].id,
                course="BS",
                department="DS",
                graduation_year=2027,
                cgpa=8,
                skills="SQL",
            )
            db.session.add(row)
            db.session.flush()
            ids[name] = row.id
        for name in ("acme", "zeta"):
            users[name] = user(name, "company")
            row = Company(
                user_id=users[name].id, name=name, industry="IT", location="Kolkata", status="approved"
            )
            db.session.add(row)
            db.session.flush()
            ids[name] = row.id
            drive = Drive(
                company_id=row.id,
                title=f"{name} analyst",
                salary=10,
                cgpa_requirement=7,
                experience_required=0,
                skills_required="SQL",
                deadline=today() + timedelta(days=7),
                status="approved",
            )
            db.session.add(drive)
            db.session.flush()
            ids[f"{name}_drive"] = drive.id
        db.session.commit()
        headers = {name: {"Authorization": f"Bearer {issue_token(row)}"} for name, row in users.items()}
    return SimpleNamespace(ids=SimpleNamespace(**ids), headers=SimpleNamespace(**headers))


@pytest.fixture
def application(client, people):
    """Asha's application to Acme."""
    response = client.post(f"/student/apply/{people.ids.acme_drive}", headers=people.headers.asha)
    assert response.status_code == 201
    return client.get("/student/my-applications", headers=people.headers.asha).json[0]["id"]
