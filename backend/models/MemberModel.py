from sqlalchemy import CheckConstraint, Column, Date, Float, ForeignKey, Integer, String
from Backend.database import Base
from Backend.time import today


class MemberProfile(Base):
    __tablename__ = "member_profiles"
    __table_args__ = (
        CheckConstraint("height_cm >= 80 AND height_cm <= 250"),
        CheckConstraint("weight_kg >= 20 AND weight_kg <= 400"),
    )
    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    coach_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    membership_plan_id = Column(
        Integer, ForeignKey("membership_plans.id"), nullable=False
    )
    age = Column(Integer, nullable=False)
    height_cm = Column(Float, nullable=False)
    weight_kg = Column(Float, nullable=False)
    target_weight_kg = Column(Float, nullable=False)
    fitness_goal = Column(String(80), nullable=False)
    start_date = Column(Date, default=today, nullable=False)
    renewal_date = Column(Date, nullable=False)
