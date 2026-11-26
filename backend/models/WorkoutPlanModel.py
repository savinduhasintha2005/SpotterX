"""One dated workout contains ordered exercises for one member."""

from sqlalchemy import Index, CheckConstraint, Column, Date, ForeignKey, Integer, String
from Backend.database import Base


class WorkoutPlan(Base):
    __tablename__ = "workout_plans"
    __table_args__ = (
        Index("ix_workouts_gym_date_id", "gym_id", "scheduled_date", "id"),
        Index("ix_workouts_member_date", "member_id", "scheduled_date"),
    )
    id = Column(Integer, primary_key=True)
    gym_id = Column(Integer, ForeignKey("gyms.id"), nullable=False, index=True)
    coach_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    member_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(100), nullable=False)
    category = Column(String(30), default="Full body", nullable=False)
    scheduled_date = Column(Date, nullable=False, index=True)
    duration_minutes = Column(Integer, default=50, nullable=False)
    notes = Column(String(2000), default="", nullable=False)
    revised_from_id = Column(Integer, ForeignKey("workout_plans.id"), nullable=True)


class Exercise(Base):
    __tablename__ = "exercises"
    __table_args__ = (CheckConstraint("sets >= 1 AND sets <= 10"),)
    id = Column(Integer, primary_key=True)
    workout_plan_id = Column(
        Integer, ForeignKey("workout_plans.id"), nullable=False, index=True
    )
    position = Column(Integer, nullable=False)
    name = Column(String(100), nullable=False)
    demo_key = Column(String(40), default="", server_default="", nullable=False)
    sets = Column(Integer, nullable=False)
    reps = Column(String(30), nullable=False)
    rest_seconds = Column(Integer, default=60, nullable=False)
    instructions = Column(String(1000), default="", nullable=False)
