from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import accessible_member, gym_user, member
from backend.models import User, Attendance
from backend.repositories.AttendanceRepository import check_in_today, history_query
from backend.repositories.common import row_dict

router = APIRouter(prefix="/attendance", tags=["Attendance"])


def attendance_data(visit: Attendance, account: User):
    return {
        **row_dict(visit),
        "member_name": account.name,
        "member_avatar_seed": account.avatar_seed,
    }


@router.post("/check-in")
def check_in(user: User = Depends(member), db: Session = Depends(get_db)):
    """Check in for the current Asia/Colombo date, or return today's existing visit."""
    visit = check_in_today(db, user)
    if visit is None:
        raise HTTPException(
            401, "Please sign in again.", headers={"WWW-Authenticate": "Bearer"}
        )
    return attendance_data(visit, user)


@router.get("")
def history(
    member_id: int | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    visit_date: date | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    search: str = Query("", max_length=100),
    user: User = Depends(gym_user),
    db: Session = Depends(get_db),
):
    query = history_query(db, user)
    if from_date and to_date and from_date > to_date:
        raise HTTPException(422, "The end date must be on or after the start date.")
    if from_date:
        query = query.filter(Attendance.visit_date >= from_date)
    if to_date:
        query = query.filter(Attendance.visit_date <= to_date)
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
    items = [attendance_data(entry, members[entry.member_id]) for entry in rows]
    return {"items": items, "total": query.count()}
