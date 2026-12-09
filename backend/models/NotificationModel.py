"""Notifications, schedule requests and in-app support tickets."""

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Index
from backend.database import Base
from backend.time import now


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_user_unread", "user_id", "is_read"),)
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(100), nullable=False)
    message = Column(String(1500), nullable=False)
    kind = Column(String(20), default="info", nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=now, nullable=False)


class ScheduleRequest(Base):
    __tablename__ = "schedule_requests"
    __table_args__ = (
        Index("ix_requests_gym_created", "gym_id", "created_at"),
        Index("ix_requests_member_status", "member_id", "status"),
    )
    id = Column(Integer, primary_key=True)
    member_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    coach_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    gym_id = Column(Integer, ForeignKey("gyms.id"), nullable=False)
    goal = Column(String(100), nullable=False)
    days_per_week = Column(Integer, nullable=False)
    notes = Column(String(1000), default="", nullable=False)
    status = Column(String(20), default="pending", nullable=False)
    created_at = Column(DateTime(timezone=True), default=now, nullable=False)


class SupportTicket(Base):
    __tablename__ = "support_tickets"
    __table_args__ = (
        Index("ix_support_gym_user_created", "gym_id", "user_id", "created_at"),
    )
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    gym_id = Column(Integer, ForeignKey("gyms.id"), nullable=False)
    subject = Column(String(100), nullable=False)
    message = Column(String(2000), nullable=False)
    status = Column(String(20), default="open", nullable=False)
    reply = Column(String(2000), default="", nullable=False)
    created_at = Column(DateTime(timezone=True), default=now, nullable=False)
