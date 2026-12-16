from datetime import date
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from typing import Literal
from backend.database import get_db
from backend.dependencies import gym_user, owner, staff, accessible_member
from backend.models import User
from backend.schemas.MemberSchema import MemberCreate, MemberUpdate
from backend.services import MemberService as service
from backend.services.MembershipService import list_plans

router = APIRouter(prefix="/members", tags=["Members"])


@router.get("")
def directory(
    search: str = Query("", max_length=100),
    limit: int = Query(100, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: Literal["all", "active", "inactive", "review"] = "all",
    from_date: date | None = None,
    to_date: date | None = None,
    user: User = Depends(gym_user),
    db: Session = Depends(get_db),
):
    if user.role == "member":
        raise HTTPException(403, "Members cannot view the directory.")
    return service.list_members(db, user, search, limit, offset, status, from_date, to_date)


@router.get("/options")
def options(
    limit: int = Query(500, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: User = Depends(staff),
    db: Session = Depends(get_db),
):
    return service.member_options(db, user, limit, offset)


@router.get("/membership-options")
def membership_options(user: User = Depends(staff), db: Session = Depends(get_db)):
    """Return plans for staff managing the roster."""
    return list_plans(db, user)


@router.get("/me")
def my_profile(user: User = Depends(gym_user), db: Session = Depends(get_db)):
    if user.role != "member":
        raise HTTPException(403, "Only a member has this profile.")
    return service.member_data(db, user)


@router.post("", status_code=201)
def create(
    form: MemberCreate, user: User = Depends(staff), db: Session = Depends(get_db)
):
    return service.create_member(db, user, form)


@router.get("/{member_id}")
def read(member_id: int, user: User = Depends(gym_user), db: Session = Depends(get_db)):
    account, profile = accessible_member(db, user, member_id)
    return service.member_data(db, account)


@router.patch("/{member_id}")
def update(
    member_id: int,
    form: MemberUpdate,
    user: User = Depends(owner),
    db: Session = Depends(get_db),
):
    return service.update_member(db, user, member_id, form)
