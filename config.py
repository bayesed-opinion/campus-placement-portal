import os
from datetime import timedelta
from pathlib import Path

from celery.schedules import crontab
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
MIN_SECRET_LENGTH = 32
MAX_RESUME_BYTES = 5 * 1024 * 1024


def load_config():
    """Read settings from the environment, or from a .env file next to this one."""
    load_dotenv(BASE_DIR / ".env")
    data_dir = Path(os.environ.get("DATA_DIR", BASE_DIR / "instance")).resolve()
    redis_url = os.environ.get("REDIS_URL")
    return {
        "SECRET_KEY": os.environ.get("SECRET_KEY"),
        "TOKEN_LIFETIME": timedelta(hours=24),
        "DATA_DIR": data_dir,
        "SQLALCHEMY_DATABASE_URI": os.environ.get(
            "DATABASE_URL", f"sqlite:///{(data_dir / 'placement_portal.db').as_posix()}"
        ),
        # Leaves room for the multipart headers around a resume of the maximum size.
        "MAX_CONTENT_LENGTH": MAX_RESUME_BYTES + 64 * 1024,
        "MAIL_SERVER": os.environ.get("MAIL_SERVER", "smtp.gmail.com"),
        "MAIL_PORT": int(os.environ.get("MAIL_PORT", "587")),
        "MAIL_USE_TLS": True,
        "MAIL_USERNAME": os.environ.get("MAIL_USERNAME"),
        "MAIL_PASSWORD": os.environ.get("MAIL_PASSWORD"),
        "MAIL_DEFAULT_SENDER": os.environ.get("MAIL_USERNAME"),
        "REDIS_URL": redis_url,
    }


def cache_config(redis_url):
    if redis_url:
        return {"CACHE_TYPE": "RedisCache", "CACHE_REDIS_URL": redis_url, "CACHE_DEFAULT_TIMEOUT": 300}
    return {"CACHE_TYPE": "SimpleCache", "CACHE_DEFAULT_TIMEOUT": 300}


def celery_config(redis_url):
    """Without Redis, tasks run inside the web process so exports still work in development."""
    return {
        "broker_url": redis_url or "memory://",
        "task_always_eager": not redis_url,
        "task_ignore_result": True,
        "timezone": "Asia/Kolkata",
        "beat_schedule": {
            "daily-reminder-9am": {
                "task": "tasks.send_daily_reminders",
                "schedule": crontab(hour=9, minute=0),
            },
            "monthly-admin-report": {
                "task": "tasks.send_monthly_report",
                "schedule": crontab(day_of_month=1, hour=0, minute=0),
            },
        },
    }
