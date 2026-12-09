from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import gym_user, owner
from backend.models import User
from backend.schemas.MembershipSchema import (
    MembershipForm,
    MembershipUpdateForm,
)
from backend.services import MembershipService as service

router = APIRouter(
    prefix="/memberships",
    tags=["Membership Plans"]
)


@router.get("")
def plans(
    user: User = Depends(gym_user),
    db: Session = Depends(get_db)
):
    return service.list_plans(db, user)


@router.post("", status_code=201)
def create(
    form: MembershipForm,
    user: User = Depends(owner),
    db: Session = Depends(get_db)
):
    return service.create_plan(db, user, form)


@router.patch("/{plan_id}")
def update(
    plan_id: int,
    form: MembershipUpdateForm,
    user: User = Depends(owner),
    db: Session = Depends(get_db)
):
    return service.update_plan(db, user, plan_id, form)