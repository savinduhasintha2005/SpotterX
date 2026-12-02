from datetime import date
from typing import Any, Optional

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.models.MemberModel import MemberProfile
from backend.models.PaymentModel import Payment
from backend.models.UserModel import User
from backend.repositories.PaymentRepository import PaymentRepository
from backend.schemas.PaymentSchema import PaymentCreate
from backend.time import today


class PaymentService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = PaymentRepository(db)

    def record_payment(self, *, actor: User, payload: PaymentCreate) -> dict[str, Any]:
        role = (getattr(actor, "role", "") or "").lower()
        if role not in {"owner", "admin"}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only gym owners can record payments.",
            )

        actor_gym_id = getattr(actor, "gym_id", None)
        if actor_gym_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Owner is not assigned to a gym.",
            )

        try:
            # Lock the target member profile row inside the transaction to prevent race conditions
            member_profile = (
                self.db.query(MemberProfile)
                .filter(MemberProfile.user_id == payload.member_id)
                .with_for_update()
                .one_or_none()
            )
            if member_profile is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Member profile not found.",
                )

            profile_gym_id = getattr(member_profile, "gym_id", None)
            if profile_gym_id is not None and profile_gym_id != actor_gym_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Cannot record payment for a member from another gym.",
                )

            overlap = self.repo.find_overlapping(
                member_id=payload.member_id,
                period_start=payload.period_start,
                period_end=payload.period_end,
            )
            if overlap is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Payment period overlaps with an existing payment.",
                )

            payment = Payment(
                gym_id=actor_gym_id,
                member_id=payload.member_id,
                recorded_by=actor.id,
                amount=payload.amount,
                paid_on=payload.paid_on or today(),
                period_start=payload.period_start,
                period_end=payload.period_end,
                method=payload.method,
                reference=payload.reference,
            )
            self.db.add(payment)

            current_renewal: Optional[date] = getattr(member_profile, "renewal_date", None)
            if current_renewal is None or payload.period_end > current_renewal:
                member_profile.renewal_date = payload.period_end

            self.db.commit()
            self.db.refresh(payment)

            return {
                "id": payment.id,
                "gym_id": payment.gym_id,
                "member_id": payment.member_id,
                "recorded_by": payment.recorded_by,
                "amount": payment.amount,
                "paid_on": payment.paid_on,
                "period_start": payment.period_start,
                "period_end": payment.period_end,
                "method": payment.method,
                "reference": payment.reference,
                "renewal_date": getattr(member_profile, "renewal_date", None),
            }
        except HTTPException:
            self.db.rollback()
            raise
        except IntegrityError as exc:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Duplicate or conflicting payment record.",
            ) from exc
        except Exception:
            self.db.rollback()
            raise

    def list_payments(
        self,
        *,
        actor: User,
        member_id: Optional[int] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Payment]:
        role = (getattr(actor, "role", "") or "").lower()
        if role == "coach":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Coaches do not have access to billing records.",
            )

        if role in {"owner", "admin"}:
            query = self.repo.history_query(
                gym_id=getattr(actor, "gym_id", None),
                member_id=member_id,
            )
        else:
            # Member can only see their own payments
            query = self.repo.history_query(member_id=actor.id)

        return query.offset(offset).limit(limit).all()