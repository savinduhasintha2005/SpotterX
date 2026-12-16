from datetime import date
from decimal import Decimal
from typing import Any, Optional

from fastapi import HTTPException, status
from sqlalchemy import String, cast, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.models import MembershipPlan
from backend.models.MemberModel import MemberProfile
from backend.models.PaymentModel import Payment
from backend.models.UserModel import User
from backend.repositories.PaymentRepository import PaymentRepository
from backend.repositories.common import row_dict
from backend.schemas.PaymentSchema import PaymentCreate
from backend.time import today


class PaymentService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = PaymentRepository(db)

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
    ) -> dict[str, Any]:
        try:
            member = (
                self.db.query(User)
                .filter(
                    User.id == payload.member_id,
                    User.gym_id == actor.gym_id,
                    User.role == "member",
                )
                .first()
            )
            if member is None:
                raise HTTPException(404, "Member not found.")
            member_profile = (
                self.db.query(MemberProfile)
                .filter(MemberProfile.user_id == member.id)
                .with_for_update()
                .one_or_none()
            )
            if member_profile is None:
                raise HTTPException(404, "Member profile not found.")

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
                gym_id=actor.gym_id,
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
                **self._payment_data(payment, member),
                "renewal_date": member_profile.renewal_date,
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

    @staticmethod
    def _payment_data(payment: Payment, member: User) -> dict[str, Any]:
        return {
            **row_dict(payment),
            "member_name": member.name,
            "member_avatar_seed": member.avatar_seed,
            "receipt_number": payment.receipt_number,
        }

    def _history_query(self, actor: User, member_id: int | None = None):
        if actor.role == "coach":
            raise HTTPException(403, "Coaches do not have access to billing records.")
        if actor.role == "member":
            member_id = actor.id
        return self.repo.history_query(gym_id=actor.gym_id, member_id=member_id)

    def list_payments(
        self,
        *,
        actor: User,
        member_id: int | None = None,
        search: str = "",
        from_date: date | None = None,
        to_date: date | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        query = self._history_query(actor, member_id).join(User, User.id == Payment.member_id)
        if from_date and to_date and from_date > to_date:
            raise HTTPException(422, "The end date must be on or after the start date.")
        if from_date:
            query = query.filter(Payment.paid_on >= from_date)
        if to_date:
            query = query.filter(Payment.paid_on <= to_date)
        search = search.strip()
        if search:
            filters = [
                User.name.icontains(search, autoescape=True),
                Payment.reference.icontains(search, autoescape=True),
                Payment.method.icontains(search, autoescape=True),
            ]
            receipt_id = search.upper().removeprefix("SX-").lstrip("0")
            if receipt_id.isascii() and receipt_id.isdecimal():
                filters.append(cast(Payment.id, String) == receipt_id)
            query = query.filter(or_(*filters))
        total = query.count()
        rows = query.add_entity(User).offset(offset).limit(limit).all()
        return {
            "items": [self._payment_data(payment, member) for payment, member in rows],
            "total": total,
        }

    def get_summary(self, *, actor: User) -> dict[str, Any]:
        current_date = today()
        month_start = current_date.replace(day=1)
        base_query = self._history_query(actor).order_by(None)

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
            "gym_id": actor.gym_id,
            "total_count": int(total_count or 0),
            "total_amount": Decimal(str(total_amount or 0)),
            "current_month_count": int(month_count or 0),
            "current_month_amount": Decimal(str(month_amount or 0)),
        }