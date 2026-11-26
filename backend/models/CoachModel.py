"""Details which only coach accounts need."""

from sqlalchemy import Column, ForeignKey, Integer, String
from Backend.database import Base


class CoachProfile(Base):
    __tablename__ = "coach_profiles"
    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    specialty = Column(String(100), default="Strength & conditioning", nullable=False)
    bio = Column(String(1000), default="", nullable=False)
