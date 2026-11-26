import os

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.config import csrf_cookie_name
from backend.database import get_db
from backend.dependencies import gym_context, owner_context, platform_admin
from backend.models import PlatformPlan, User
from backend.repositories.common import row_dict
from backend.schemas.PlatformSchema import ApplicationDecision
from backend.services.PlatformService import account_data, gym_detail, list_gyms, review_application

router = APIRouter(prefix="/platform", tags=["Platform access"])


@router.get("/config")
def public_configuration():
    return {
        "testing": os.getenv("APP_ENV") == "testing",
        "csrf_cookie_name": csrf_cookie_name(),
        "registration_open": True,
    }


@router.get("/plans")
def public_plans(db: Session = Depends(get_db)):
    return [
        row_dict(plan)
        for plan in db.query(PlatformPlan)
        .filter(PlatformPlan.is_active.is_(True))
        .order_by(PlatformPlan.sort_order, PlatformPlan.id)
    ]


@router.get("/me")
def my_subscription(user: User = Depends(owner_context), db: Session = Depends(get_db)):
    return gym_detail(db, user.gym_id)


@router.get("/access")
def access_status(user: User = Depends(gym_context), db: Session = Depends(get_db)):
    account = account_data(db, user)
    return {
        "can_access_gym": account["can_access_gym"],
        "subscription_status": account["subscription_status"],
    }



admin_router = APIRouter(prefix="/admin", tags=["Gym applications"])


@admin_router.get("/gyms")
def registered_gyms(
    status: str = "pending_review",
    limit: int = Query(100, ge=1, le=100),
    offset: int = Query(0, ge=0),
    admin: User = Depends(platform_admin),
    db: Session = Depends(get_db),
):
    return list_gyms(db, "", status, limit, offset)


@admin_router.get("/gyms/{gym_id}")
def read_application(
    gym_id: int,
    admin: User = Depends(platform_admin),
    db: Session = Depends(get_db),
):
    return gym_detail(db, gym_id, admin=True)


@admin_router.patch("/gyms/{gym_id}/application")
def decide_application(
    gym_id: int,
    form: ApplicationDecision,
    admin: User = Depends(platform_admin),
    db: Session = Depends(get_db),
):
    return review_application(db, admin, gym_id, form)
