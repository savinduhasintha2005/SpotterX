"""Store in-app notifications inside the caller's transaction."""

from backend.models import Notification


def notify(db, user_id, title, message, kind="info"):
    notification = Notification(
        user_id=user_id, title=title, message=message, kind=kind
    )
    db.add(notification)
    return notification
