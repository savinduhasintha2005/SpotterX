"""Every person has one account. Extra details live in profile tables."""

from uuid import uuid4
from sqlalchemy import (
    Index,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Integer,
    String,
)

try:
    from Backend.database import Base
    from Backend.time import today
except ImportError:
    from backend.database import Base
    from backend.time import today


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_gym_role_active", "gym_id", "role", "is_active"),
        CheckConstraint(
            "role IN ('platform_admin', 'owner', 'coach', 'member')",
            name="ck_user_role",
        ),
    )

    id = Column(Integer, primary_key=True)
    # gym_id holds the user's active/selected gym branch workspace
    gym_id = Column(Integer, ForeignKey("gyms.id"), index=True, nullable=True)
    avatar_style = Column(String(30), nullable=False, default="notionists")
    avatar_seed = Column(String(40), nullable=False, default=lambda: uuid4().hex)
    name = Column(String(100), nullable=False)
    email = Column(String(254), unique=True, nullable=False, index=True)
    password_hash = Column(String(128), nullable=False)
    role = Column(String(20), nullable=False)
    phone = Column(String(25), default="", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    token_version = Column(Integer, default=0, nullable=False)
    joined_on = Column(Date, default=today, nullable=False)
