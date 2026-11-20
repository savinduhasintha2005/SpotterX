"""A gym groups its owner, coaches, members and membership plans."""

from sqlalchemy import Column, Integer, String

try:
    from Backend.database import Base
except ImportError:
    from backend.database import Base


class Gym(Base):
    __tablename__ = "gyms"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    address = Column(String(250), nullable=False)
    contact_phone = Column(String(25), default="", nullable=False)
    description = Column(String(1000), default="", nullable=False)
    currency = Column(String(3), default="LKR", nullable=False)
    member_limit = Column(Integer, default=100, nullable=False)
