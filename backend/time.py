from datetime import datetime, timezone
from zoneinfo import ZoneInfo

GYM_TIMEZONE = ZoneInfo("Asia/Colombo")


def now():
    return datetime.now(timezone.utc)


def today():
    return datetime.now(GYM_TIMEZONE).date()
