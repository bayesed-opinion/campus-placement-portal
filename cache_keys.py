"""Cached responses are stored per user. A change removes the entries of the users it affects."""

from flask import g

from extensions import cache
from models import User

CACHED_VIEWS = {
    "admin": ("stats", "companies", "drives", "students", "applications"),
    "company": ("dashboard", "drives"),
    "student": ("dashboard", "applications"),
}


def key_for(role, view, user_id):
    return f"{role}:{view}:{user_id}"


def cached(role, view, timeout=120):
    return cache.cached(timeout=timeout, key_prefix=lambda: key_for(role, view, g.user.id))


def forget(role, user_ids):
    # Not delete_many: Flask-Caching stops at the first key that is missing.
    for user_id in user_ids:
        for view in CACHED_VIEWS[role]:
            cache.delete(key_for(role, view, user_id))


def forget_role(role):
    forget(role, [user_id for (user_id,) in User.query.filter_by(role=role).with_entities(User.id)])


def data_changed(company=None, student=None, all_students=False):
    """Call after a commit. Admin pages show everything, so they are always refreshed."""
    forget_role("admin")
    if company:
        forget("company", [company.user_id])
    if all_students:
        forget_role("student")
    elif student:
        forget("student", [student.user_id])
