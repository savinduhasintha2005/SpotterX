from datetime import date
from decimal import Decimal
from typing import Any, Optional

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.models import MembershipPlan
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

    def _resolve_gym_id(
        self, *, actor: User, requested_gym_id: Optional[int] = None
    ) -> Optional[int]:
        role = (getattr(actor, "role", "") or "").lower()
        actor_gym_id = getattr(actor, "gym_id", None)
        if role == "platform_admin":
            return requested_gym_id if requested_gym_id is not None else actor_gym_id
        if (
            requested_gym_id is not None
            and actor_gym_id is not None
            and requested_gym_id != actor_gym_id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied for the selected gym branch.",
            )
        return actor_gym_id

    def _derive_server_amount(
        self, *, member_profile: MemberProfile, payload: PaymentCreate
    ) -> Decimal:
        plan_id = getattr(member_profile, "membership_plan_id", None)
        plan_price: Optional[Decimal] = None

        if plan_id is not None:
            plan = (
                self.db.query(MembershipPlan)
                .filter(MembershipPlan.id == plan_id)
                .first()
            )
            if plan is not None and getattr(plan, "price", None) is not None:
                plan_price = Decimal(str(plan.price))

        if payload.amount is not None:
            if plan_price is not None and payload.amount != plan_price:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Amount ({payload.amount}) does not match membership plan price ({plan_price}).",
                )
            return payload.amount

        if plan_price is not None:
            return plan_price

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to derive payment amount: no active membership plan or amount provided.",
        )

    def _compute_next_renewal_date(
        self,
        *,
        current_renewal: Optional[date],
        period_start: date,
        period_end: date,
    ) -> date:
        if current_renewal is not None and current_renewal >= period_start:
            duration_days = max(0, (period_end - period_start).days)
            candidate = current_renewal if duration_days == 0 else period_end
            return max(current_renewal, candidate)
        return (
            period_end
            if current_renewal is None
            else max(current_renewal, period_end)
        )

    def record_payment(
        self,
        *,
        actor: User,
        payload: PaymentCreate,
        gym_id: Optional[int] = None,
    ) -> dict[str, Any]:
        role = (getattr(actor, "role", "") or "").lower()
        if role not in {"owner", "admin", "platform_admin"}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only gym owners can record payments.",
            )

        target_gym_id = self._resolve_gym_id(actor=actor, requested_gym_id=gym_id)
        if target_gym_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Owner is not assigned to a gym.",
            )

        try:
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
            if profile_gym_id is not None and profile_gym_id != target_gym_id:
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

            final_amount = self._derive_server_amount(
                member_profile=member_profile,
                payload=payload,
            )
            paid_date = payload.paid_on or today()

            payment = Payment(
                gym_id=target_gym_id,
                member_id=payload.member_id,
                recorded_by=actor.id,
                amount=final_amount,
                paid_on=paid_date,
                period_start=payload.period_start,
                period_end=payload.period_end,
                method=payload.method,
                reference=payload.reference,
            )
            self.db.add(payment)

            current_renewal: Optional[date] = getattr(
                member_profile, "renewal_date", None
            )
            member_profile.renewal_date = self._compute_next_renewal_date(
                current_renewal=current_renewal,
                period_start=payload.period_start,
                period_end=payload.period_end,
            )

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
        gym_id: Optional[int] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        role = (getattr(actor, "role", "") or "").lower()
        if role == "coach":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Coaches do not have access to billing records.",
            )

        if role in {"owner", "admin", "platform_admin"}:
            scoped_gym_id = self._resolve_gym_id(actor=actor, requested_gym_id=gym_id)
            query = self.repo.history_query(
                gym_id=scoped_gym_id,
                member_id=member_id,
            )
        else:
            query = self.repo.history_query(member_id=actor.id)

        total = query.count()
        items = query.offset(offset).limit(limit).all()
        return {"items": items, "total": total}

    def get_summary(
        self,
        *,
        actor: User,
        gym_id: Optional[int] = None,
    ) -> dict[str, Any]:
        role = (getattr(actor, "role", "") or "").lower()
        if role == "coach":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Coaches do not have access to billing summaries.",
            )

        current_date = today()
        month_start = current_date.replace(day=1)

        if role in {"owner", "admin", "platform_admin"}:
            scoped_gym_id = self._resolve_gym_id(actor=actor, requested_gym_id=gym_id)
            base_query = self.db.query(Payment)
            if scoped_gym_id is not None:
                base_query = base_query.filter(Payment.gym_id == scoped_gym_id)
        else:
            scoped_gym_id = getattr(actor, "gym_id", None)
            base_query = self.db.query(Payment).filter(Payment.member_id == actor.id)

        total_count, total_amount = base_query.with_entities(
            func.count(Payment.id),
            func.coalesce(func.sum(Payment.amount), 0),
        ).one()

        month_count, month_amount = (
            base_query.filter(
                Payment.paid_on >= month_start,
                Payment.paid_on <= current_date,
            )
            .with_entities(
                func.count(Payment.id),
                func.coalesce(func.sum(Payment.amount), 0),
            )
            .one()
        )

        return {
            "gym_id": scoped_gym_id,
            "total_count": int(total_count or 0),
            "total_amount": Decimal(str(total_amount or 0)),
            "current_month_count": int(month_count or 0),
            "current_month_amount": Decimal(str(month_amount or 0)),
        }