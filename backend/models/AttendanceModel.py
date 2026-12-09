"""One check-in per member per local calendar day."""

from sqlalchemy import (
    Index,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    UniqueConstraint,
)
from backend.database import Base
from backend.time import now, today


class Attendance(Base):
    __tablename__ = "attendance"
    __table_args__ = (
        Index(
            "ix_attendance_gym_date", 
            "gym_id", 
            "visit_date"
            ),
        # same day duplicate prevention
        UniqueConstraint(
            "member_id",
            "visit_date", 
            name="uq_daily_attendance"
            ),
            
    )
    id = Column(Integer, primary_key=True)

    member_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    gym_id = Column(Integer, ForeignKey("gyms.id"), nullable=False, index=True)

    visit_date = Column(Date, default=today, nullable=False)

    checked_in_at = Column(DateTime(timezone=True), default=now, nullable=False)
