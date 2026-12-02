from datetime import date
from typing import Optional

from sqlalchemy import and_, select
from sqlalchemy.orm import Query, Session

from backend.models.PaymentModel import Payment


class PaymentRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def history_query(
        self,
        *,
        gym_id: Optional[int] = None,
        member_id: Optional[int] = None,
    ) -> Query:
        query = self.db.query(Payment)
        if gym_id is not None:
            query = query.filter(Payment.gym_id == gym_id)
        if member_id is not None:
            query = query.filter(Payment.member_id == member_id)
        return query.order_by(Payment.paid_on.desc(), Payment.id.desc())

    def find_overlapping(
        self,
        *,
        member_id: int,
        period_start: date,
        period_end: date,
    ) -> Optional[Payment]:
        stmt = (
            select(Payment)
            .where(
                and_(
                    Payment.member_id == member_id,
                    Payment.period_start <= period_end,
                    Payment.period_end >= period_start,
                )
            )
            .limit(1)
        )
        return self.db.execute(stmt).scalar_one_or_none()