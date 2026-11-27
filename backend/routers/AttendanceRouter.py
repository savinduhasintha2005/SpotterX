from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from datetime import date
from backend.database import get_db
from backend.dependencies import gym_user, accessible_member
from backend.models import User, Attendance
from backend.repositories.common import row_dict
from backend.repositories.AttendanceRepository import history_query

router = APIRouter(prefix="/attendance", tags=["Attendance"])


@router.get("")
def history(
    member_id: int | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    visit_date: date | None = None,
    search: str = Query("", max_length=100),
    user: User = Depends(gym_user),
    db: Session = Depends(get_db),
):
    query = history_query(db, user)
    if visit_date:
        query = query.filter(Attendance.visit_date == visit_date)
    if search:
        query = query.filter(
            Attendance.member_id.in_(
                db.query(User.id).filter(User.name.ilike("%" + search + "%"))
            )
        )
    if member_id is not None:
        accessible_member(db, user, member_id)
        query = query.filter(Attendance.member_id == member_id)
    rows = (
        query.order_by(Attendance.visit_date.desc(), Attendance.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    member_ids = {entry.member_id for entry in rows}
    members = (
        {
            account.id: account
            for account in db.query(User).filter(User.id.in_(member_ids))
        }
        if rows
        else {}
    )
    items = []
    for entry in rows:
        item = row_dict(entry)
        account = members[entry.member_id]
        item["member_name"] = account.name
        item["member_avatar_seed"] = account.avatar_seed
        items.append(item)
    return {"items": items, "total": query.count()}
