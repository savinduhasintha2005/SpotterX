from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import Notification, User
from backend.repositories.common import row_dict

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("/summary")
def notification_summary(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    unread = db.query(Notification).filter_by(user_id=user.id, is_read=False).count()
    return {"unread": unread}


@router.get("")
def notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [
        row_dict(item)
        for item in db.query(Notification)
        .filter_by(user_id=user.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(100)
    ]
