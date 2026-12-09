"""Reusable exercise lineups shared within one gym branch."""

from sqlalchemy import Column, DateTime, ForeignKey, Index, Integer, JSON, String

from backend.database import Base
from backend.time import now


class ExercisePack(Base):
    __tablename__ = "exercise_packs"
    __table_args__ = (Index("ix_exercise_packs_gym_category", "gym_id", "category"),)

    id = Column(Integer, primary_key=True)
    gym_id = Column(Integer, ForeignKey("gyms.id"), nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String(100), nullable=False)
    category = Column(String(30), nullable=False)
    duration_minutes = Column(Integer, nullable=False)
    notes = Column(String(2000), default="", nullable=False)
    exercises = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), default=now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=now, nullable=False)
