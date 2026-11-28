"""Role-scoped dashboard endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import gym_user
from backend.models import User
from backend.schemas.DashboardSchema import DashboardResponse
from backend.services.DashboardService import summary

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("", response_model=DashboardResponse)
@router.get("/summary", response_model=DashboardResponse)
def dashboard_summary(
    user: User = Depends(gym_user),
    db: Session = Depends(get_db),
) -> DashboardResponse:
    """Return role-appropriate dashboard aggregates for the caller's gym scope."""
    return summary(db, user)
