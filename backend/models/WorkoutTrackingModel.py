"""Sessions and completed sets preserve what a member actually did."""

from sqlalchemy import (
    Index,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    UniqueConstraint,
)
from Backend.database import Base


class WorkoutSession(Base):
    __tablename__ = "workout_sessions"
    __table_args__ = (
        Index("ix_sessions_member_date", "member_id", "session_date"),
        UniqueConstraint("workout_plan_id", "member_id", name="uq_workout_session"),
    )
    id = Column(Integer, primary_key=True)
    workout_plan_id = Column(Integer, ForeignKey("workout_plans.id"), nullable=False)
    member_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    session_date = Column(Date, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class CompletedSet(Base):
    __tablename__ = "completed_sets"
    __table_args__ = (
        UniqueConstraint(
            "session_id", "exercise_id", "set_number", name="uq_completed_set"
        ),
    )
    id = Column(Integer, primary_key=True)
    session_id = Column(
        Integer, ForeignKey("workout_sessions.id"), nullable=False, index=True
    )
    exercise_id = Column(Integer, ForeignKey("exercises.id"), nullable=False)
    set_number = Column(Integer, nullable=False)
    actual_reps = Column(Integer, nullable=False)
    weight_kg = Column(Float, default=0, nullable=False)
