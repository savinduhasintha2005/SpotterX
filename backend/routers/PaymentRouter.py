from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import gym_user, owner
from backend.models.UserModel import User
from backend.schemas.PaymentSchema import (
    PaymentCreate,
    PaymentListResponse,
    PaymentResponse,
    PaymentSummaryResponse,
)
from backend.services.PaymentService import PaymentService

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post("", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
def create_payment(
    payload: PaymentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(owner),
) -> dict:
    service = PaymentService(db)
    return service.record_payment(
        actor=current_user,
        payload=payload,
    )


@router.get("", response_model=PaymentListResponse)
def get_payments(
    member_id: Optional[int] = Query(default=None),
    search: str = Query("", max_length=100),
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(gym_user),
) -> dict:
    service = PaymentService(db)
    return service.list_payments(
        actor=current_user,
        member_id=member_id,
        search=search,
        from_date=from_date,
        to_date=to_date,
        limit=limit,
        offset=offset,
    )


@router.get("/summary", response_model=PaymentSummaryResponse)
def get_payments_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(gym_user),
) -> dict:
    service = PaymentService(db)
    return service.get_summary(
        actor=current_user,
    )