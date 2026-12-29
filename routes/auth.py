from flask import Blueprint, jsonify
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from cache_keys import data_changed
from models import Company, Student, User, db
from security import issue_token
from validation import InvalidInput, email, json_body, number, text

MIN_PASSWORD_LENGTH = 8

auth_bp = Blueprint("auth", __name__)


@auth_bp.post("/login")
def login():
    data = json_body()
    username, password = data.get("username"), data.get("password")
    if not isinstance(username, str) or not isinstance(password, str) or not username or not password:
        raise InvalidInput("Please enter your username and password.")
    user = User.query.filter_by(username=username).first()
    if not user or not check_password_hash(user.password, password):
        return jsonify(message="Invalid username or password"), 401
    if not user.active:
        return jsonify(message="Account is blacklisted. Please contact admin."), 403
    if user.role == "company" and user.company.status != "approved":
        return jsonify(message="Admin approval pending. Please wait."), 403
    return jsonify(token=issue_token(user), role=user.role, message="Login successful")


def new_user(data, role):
    password = data.get("password")
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
        raise InvalidInput(f"Password must have at least {MIN_PASSWORD_LENGTH} characters.")
    return User(
        name=text(data, "name", 100),
        email=email(data),
        username=text(data, "username", 50),
        password=generate_password_hash(password),
        role=role,
    )


def register(user, profile):
    # The database decides whether the name is free, so two simultaneous requests cannot both succeed.
    db.session.add(user)
    try:
        db.session.flush()
        profile.user_id = user.id
        db.session.add(profile)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(message="That username or email is already registered."), 409
    data_changed()
    return None


@auth_bp.post("/register/student")
def register_student():
    data = json_body()
    user = new_user(data, "student")
    student = Student(
        course=text(data, "course", 100),
        department=text(data, "department", 100),
        graduation_year=number(data, "graduation_year", 1950, 2100, int),
        cgpa=number(data, "cgpa", 0, 10),
        skills=text(data, "skills", 200),
        experience=0,
    )
    return register(user, student) or (jsonify(message="Registration successful. You can now login."), 201)


@auth_bp.post("/register/company")
def register_company():
    data = json_body()
    user = new_user(data, "company")
    company = Company(
        name=user.name,
        industry=text(data, "industry", 100),
        location=text(data, "location", 200),
        status="pending",
    )
    return register(user, company) or (
        jsonify(message="Registration successful. Please wait for admin approval."),
        201,
    )
