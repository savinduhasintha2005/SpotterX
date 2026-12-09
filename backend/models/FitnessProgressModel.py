"""Keep historical measurements instead of overwriting earlier progress."""

from sqlalchemy import (
    Column,
    Date,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from backend.database import Base
from backend.time import today


class FitnessProgress(Base):
    __tablename__ = "fitness_progress"
    __table_args__ = (
        UniqueConstraint("member_id", "recorded_on", name="uq_daily_measurement"),
    )
    id = Column(Integer, primary_key=True)
    member_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    recorded_on = Column(Date, default=today, nullable=False)
    weight_kg = Column(Float, nullable=False)
    height_cm = Column(Float, nullable=False)
    notes = Column(String(500), default="", nullable=False)
