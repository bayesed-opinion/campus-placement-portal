from datetime import datetime
from zoneinfo import ZoneInfo


def today():
    """Deadlines follow Indian time, wherever the server runs."""
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()
