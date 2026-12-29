from datetime import UTC, datetime

import jwt
from flask import abort, current_app, g, request

from models import User, db


def issue_token(user):
    # PyJWT only accepts a string subject when decoding.
    claims = {
        "sub": str(user.id),
        "role": user.role,
        "exp": datetime.now(UTC) + current_app.config["TOKEN_LIFETIME"],
    }
    return jwt.encode(claims, current_app.config["SECRET_KEY"], algorithm="HS256")


def user_from_request():
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        abort(401, description="Please sign in.")
    try:
        claims = jwt.decode(
            token,
            current_app.config["SECRET_KEY"],
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
        user = db.session.get(User, int(claims["sub"]))
    except (jwt.InvalidTokenError, ValueError):
        abort(401, description="Your session has expired. Please sign in again.")
    if user is None or not user.active:
        abort(401, description="This account is not active.")
    return user


def require_role(*roles):
    """Build a before_request hook, so every route in a blueprint is covered, including new ones."""

    def check():
        g.user = user_from_request()
        if g.user.role not in roles:
            abort(403, description="You do not have access to this page.")

    return check
