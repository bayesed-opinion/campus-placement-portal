import math
from datetime import date

from flask import request


class InvalidInput(ValueError):
    """The message is shown to the user."""


def json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise InvalidInput("Send the details as a JSON object.")
    return data


def text(data, field, max_length, required=True):
    value = data.get(field)
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value.strip()):
        raise InvalidInput(f"Please fill in {label(field)}.")
    if len(value.strip()) > max_length:
        raise InvalidInput(f"{label(field).capitalize()} must be {max_length} characters or fewer.")
    return value.strip()


def number(data, field, low, high, kind=float, default=None):
    value = data.get(field)
    if value in (None, "") and default is not None:
        return default
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise InvalidInput(f"{label(field).capitalize()} must be a number.") from None
    in_range = math.isfinite(result) and low <= result <= high
    if isinstance(value, bool) or not in_range or result != kind(result):
        raise InvalidInput(f"{label(field).capitalize()} must be a number from {low} to {high}.")
    return kind(result)


def day(data, field):
    try:
        return date.fromisoformat(data.get(field))
    except (TypeError, ValueError):
        raise InvalidInput(f"{label(field).capitalize()} must be a date.") from None


def email(data):
    value = text(data, "email", 120)
    name, _, domain = value.partition("@")
    if not name or "." not in domain or " " in value or "@" in domain:
        raise InvalidInput("Please enter a valid email address.")
    return value


def choice(data, field, allowed):
    value = data.get(field)
    if not isinstance(value, str) or value not in allowed:
        raise InvalidInput(f"{label(field).capitalize()} must be one of: {', '.join(sorted(allowed))}.")
    return value


def label(field):
    return {"cgpa": "CGPA", "dept": "department", "exp": "experience"}.get(field, field.replace("_", " "))
