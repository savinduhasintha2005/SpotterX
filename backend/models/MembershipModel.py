

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    ForeignKey,
    Integer,
    Numeric,
    String,
)
from Backend.database import Base


class MembershipPlan(Base):
    __tablename__ = "membership_plans"
    __table_args__ = (
        CheckConstraint("price > 0"),
        CheckConstraint("duration_days > 0"),
    )
    id = Column(Integer, primary_key=True)
    gym_id = Column(Integer, ForeignKey("gyms.id"), nullable=False, index=True)
    name = Column(String(80), nullable=False)
    price = Column(Numeric(12, 2), nullable=False)
    duration_days = Column(Integer, default=30, nullable=False)
    description = Column(
        String(500), default="Full gym access and coach support", nullable=False
    )
    is_active = Column(Boolean, default=True, nullable=False)
