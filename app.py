import os

import click
from celery import Celery, Task
from flask import Flask, jsonify, render_template
from flask.cli import with_appcontext
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException
from werkzeug.security import generate_password_hash

import tasks  # noqa: F401  (registers the Celery tasks)
from config import MIN_SECRET_LENGTH, cache_config, celery_config, load_config
from extensions import cache, mail
from models import User, db
from routes.admin import admin_bp
from routes.auth import MIN_PASSWORD_LENGTH, auth_bp
from routes.company import company_bp
from routes.files import files_bp
from routes.student import student_bp
from validation import InvalidInput


def create_app(overrides=None):
    app = Flask(__name__)
    app.config.update(load_config())
    app.config.update(overrides or {})

    if len(app.config["SECRET_KEY"] or "") < MIN_SECRET_LENGTH:
        raise RuntimeError(f"Set SECRET_KEY to a random value of at least {MIN_SECRET_LENGTH} characters.")

    # Resumes and exports are personal data, so they live outside static/ and are served by routes/files.py.
    app.config["RESUME_DIR"] = app.config["DATA_DIR"] / "resumes"
    app.config["EXPORT_DIR"] = app.config["DATA_DIR"] / "exports"
    for folder in (app.config["RESUME_DIR"], app.config["EXPORT_DIR"]):
        folder.mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    mail.init_app(app)
    cache.init_app(app, config=cache_config(app.config["REDIS_URL"]))
    init_celery(app)

    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(company_bp, url_prefix="/company")
    app.register_blueprint(student_bp, url_prefix="/student")
    app.register_blueprint(files_bp, url_prefix="/files")
    app.add_url_rule("/", "index", lambda: render_template("index.html"))

    app.register_error_handler(HTTPException, lambda e: (jsonify(message=e.description), e.code))
    app.register_error_handler(InvalidInput, lambda e: (jsonify(message=str(e)), 400))
    app.cli.add_command(create_admin)

    with app.app_context():
        db.create_all()
    return app


def init_celery(app):
    class ContextTask(Task):
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery = Celery(app.name, task_cls=ContextTask)
    celery.config_from_object(celery_config(app.config["REDIS_URL"]))
    celery.set_default()
    app.extensions["celery"] = celery


@click.command("create-admin")
@click.option("--username", prompt=True)
@click.option("--email", prompt=True)
@click.password_option()
@with_appcontext
def create_admin(username, email, password):
    """Create an administrator account."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise click.ClickException(f"The password needs at least {MIN_PASSWORD_LENGTH} characters.")
    db.session.add(
        User(
            name="Admin",
            username=username,
            email=email,
            password=generate_password_hash(password),
            role="admin",
        )
    )
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise click.ClickException("That username or email is already in use.") from None
    click.echo(f"Created admin {username}.")


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000, debug=os.environ.get("FLASK_DEBUG") == "1")
