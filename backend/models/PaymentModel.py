"""These are recorded receipts, not payment-gateway charges."""

from sqlalchemy import (
    Index,
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from backend.database import Base
from backend.time import today


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        Index("ix_payments_gym_date_id", "gym_id", "paid_on", "id"),
        CheckConstraint("amount > 0"),
        UniqueConstraint("member_id", "period_start", name="uq_payment_member_period"),
    )
    id = Column(Integer, primary_key=True)
    gym_id = Column(Integer, ForeignKey("gyms.id"), nullable=False, index=True)
    member_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    recorded_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    paid_on = Column(Date, default=today, nullable=False)
    period_start = Column(Date, nullable=False)
    period_end = Column(Date, nullable=False)
    method = Column(String(20), default="Cash", nullable=False)
    reference = Column(String(100), default="", nullable=False)

    @property
    def receipt_number(self):
        return f"SX-{self.id:05d}"
