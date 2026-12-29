"""Entry point for Celery: celery -A celery_worker worker (or beat)."""

from app import create_app

celery = create_app().extensions["celery"]
