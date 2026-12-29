import io
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app import create_app
from models import User, db
from tests.conftest import PASSWORD, PDF

PUBLIC = {"/", "/static/<path:filename>", "/auth/login", "/auth/register/student", "/auth/register/company"}


def call(client, rule, headers=None):
    method = next(iter(rule.methods - {"HEAD", "OPTIONS"}))
    url = rule.build({name: "1" if name.endswith("_id") else "x" for name in rule.arguments})[1]
    return client.open(url, method=method, headers=headers)


def test_every_private_route_needs_a_token(app, client, people):
    with app.test_request_context():
        private = [rule for rule in app.url_map.iter_rules() if rule.rule not in PUBLIC]
        assert len(private) > 20
        for rule in private:
            assert call(client, rule).status_code == 401, rule.rule


@pytest.mark.parametrize("prefix", ["admin", "company", "student"])
@pytest.mark.parametrize("person, role", [("admin", "admin"), ("acme", "company"), ("asha", "student")])
def test_roles_cannot_reach_each_others_routes(app, client, people, prefix, person, role):
    headers = getattr(people.headers, person)
    with app.test_request_context():
        for rule in app.url_map.iter_rules():
            if rule.rule.startswith(f"/{prefix}/"):
                forbidden = call(client, rule, headers).status_code == 403
                assert forbidden == (prefix != role), rule.rule


def token(app, **changes):
    claims = {"sub": "1", "exp": datetime.now(UTC) + timedelta(hours=1)} | changes
    return jwt.encode(claims, app.config["SECRET_KEY"], algorithm="HS256")


def test_bad_tokens_are_rejected(app, client, people):
    expired = token(app, exp=datetime.now(UTC) - timedelta(seconds=1))
    forged = jwt.encode(
        {"sub": "1", "exp": datetime.now(UTC) + timedelta(hours=1)}, "x" * 40, algorithm="HS256"
    )
    unsigned = jwt.encode({"sub": "1", "exp": datetime.now(UTC) + timedelta(hours=1)}, None, algorithm="none")
    for bad in (expired, forged, unsigned, token(app, sub="999"), token(app, sub="admin"), "", "nonsense"):
        assert client.get("/admin/stats", headers={"Authorization": f"Bearer {bad}"}).status_code == 401
    assert client.get("/admin/stats", headers={"Authorization": f"Bearer {token(app)}"}).status_code == 200


def test_blacklisted_user_is_signed_out(app, client, people):
    assert client.get("/student/drives", headers=people.headers.asha).status_code == 200
    with app.app_context():
        User.query.filter_by(username="asha").one().active = False
        db.session.commit()
    assert client.get("/student/drives", headers=people.headers.asha).status_code == 401


def test_sign_in_returns_a_working_token(client, people):
    response = client.post("/auth/login", json={"username": "asha", "password": PASSWORD})
    headers = {"Authorization": f"Bearer {response.json['token']}"}
    assert client.get("/student/dashboard-data", headers=headers).json["name"] == "asha"
    assert client.post("/auth/login", json={"username": "asha", "password": "wrong"}).status_code == 401


def test_cached_pages_are_not_shared(client, people):
    for path in ("/student/dashboard-data", "/student/dashboard-data"):
        assert client.get(path, headers=people.headers.asha).json["name"] == "asha"
        assert client.get(path, headers=people.headers.bela).json["name"] == "bela"
    for name in ("acme", "zeta", "acme"):
        drives = client.get("/company/my-drives", headers=getattr(people.headers, name)).json
        assert [drive["title"] for drive in drives] == [f"{name} analyst"]


def test_student_cannot_answer_another_students_offer(client, people, application):
    url = f"/student/offer-response/{application}"
    assert client.post(url, json={"accept": True}, headers=people.headers.bela).status_code == 404


def test_company_cannot_touch_another_companys_records(client, people, application):
    zeta = people.headers.zeta
    drive = people.ids.acme_drive
    assert client.get(f"/company/drive-applicants/{drive}", headers=zeta).status_code == 404
    assert client.post(f"/company/drive/close/{drive}", headers=zeta).status_code == 404
    action = client.post(
        f"/company/application/action/{application}", json={"status": "rejected"}, headers=zeta
    )
    assert action.status_code == 404


def test_resume_is_visible_only_to_those_who_need_it(client, people, application):
    upload = {"resume": (io.BytesIO(PDF), "cv.pdf")}
    assert client.post("/student/upload-resume", data=upload, headers=people.headers.asha).status_code == 200
    url = f"/files/resumes/{people.ids.asha}"
    allowed = {
        name: client.get(url, headers=getattr(people.headers, name)).status_code
        for name in vars(people.headers)
    }
    assert allowed == {"admin": 200, "asha": 200, "acme": 200, "bela": 404, "zeta": 404}
    assert client.get("/static/downloads/resume_student_1.pdf").status_code == 404


@pytest.mark.parametrize("person, other, prefix", [("asha", "bela", "student"), ("acme", "zeta", "company")])
def test_export_belongs_to_the_user_who_made_it(client, people, application, person, other, prefix):
    mine, theirs = getattr(people.headers, person), getattr(people.headers, other)
    export_id = client.post(f"/{prefix}/export-csv", headers=mine).json["task_id"]
    assert client.get(f"/{prefix}/export-status/{export_id}", headers=mine).json == {"status": "completed"}
    assert client.get(f"/{prefix}/export-status/{export_id}", headers=theirs).status_code == 404
    download = client.get(f"/files/exports/{export_id}", headers=mine)
    assert "acme analyst" in download.get_data(as_text=True)
    download.close()
    assert client.get(f"/files/exports/{export_id}", headers=theirs).status_code == 404
    assert client.get(f"/files/exports/{export_id}", headers=people.headers.admin).status_code == 404


@pytest.mark.parametrize("secret", [None, "", "too-short"])
def test_app_refuses_to_start_without_a_strong_secret(tmp_path, secret):
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app({"SECRET_KEY": secret, "DATA_DIR": tmp_path})
