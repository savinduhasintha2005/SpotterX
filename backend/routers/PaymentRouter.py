from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.UserModel import User
from backend.schemas.PaymentSchema import PaymentCreate, PaymentResponse
from backend.services.PaymentService import PaymentService

try:
    from backend.dependencies import get_current_user  # type: ignore
except ImportError:
    from backend.routers.AuthRouter import get_current_user  # type: ignore


router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post("", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
def create_payment(
    payload: PaymentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    service = PaymentService(db)
    return service.record_payment(actor=current_user, payload=payload)


@router.get("", response_model=list[PaymentResponse])
def get_payments(
    member_id: Optional[int] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list:
    service = PaymentService(db)
    return service.list_payments(
        actor=current_user,
        member_id=member_id,
        limit=limit,
        offset=offset,
    )