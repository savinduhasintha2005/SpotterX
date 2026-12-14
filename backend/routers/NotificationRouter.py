"""Routes for scoped notifications, coach schedule requests, and support tickets."""

from typing import Optional

from fastapi import APIRouter, Depends, Header, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import User
from backend.services.NotificationService import NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications"])


class ScheduleRequestCreate(BaseModel):
    coach_id: int = Field(..., gt=0)
    gym_id: int = Field(..., gt=0)
    goal: str = Field(..., min_length=1, max_length=100)
    days_per_week: int = Field(..., ge=1, le=7)
    notes: str = Field(default="", max_length=1000)


class SupportTicketCreate(BaseModel):
    gym_id: int = Field(..., gt=0)
    subject: str = Field(..., min_length=1, max_length=100)
    message: str = Field(..., min_length=1, max_length=2000)


class SupportReplyCreate(BaseModel):
    reply: str = Field(..., min_length=1, max_length=2000)


@router.get("/summary")
def notification_summary(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return NotificationService(db).get_unread_summary(user=user)


@router.get("/unread-count")
def notification_unread_count(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return NotificationService(db).get_unread_summary(user=user)


@router.get("")
def notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return NotificationService(db).list_notifications(
        user=user,
        unread_only=unread_only,
        limit=limit,
    )


@router.post("/read-all")
def mark_all_notifications_read(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return NotificationService(db).mark_all_read(user=user)


@router.patch("/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return NotificationService(db).mark_read(
        user=user,
        notification_id=notification_id,
    )


@router.post("/schedule-requests", status_code=status.HTTP_201_CREATED)
def create_schedule_request(
    payload: ScheduleRequestCreate,
    x_spotterx_gym: Optional[int] = Header(default=None, alias="X-SpotterX-Gym"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return NotificationService(db).create_schedule_request(
        user=user,
        coach_id=payload.coach_id,
        gym_id=payload.gym_id,
        goal=payload.goal,
        days_per_week=payload.days_per_week,
        notes=payload.notes,
        header_gym_id=x_spotterx_gym,
    )


@router.post("/support", status_code=status.HTTP_201_CREATED)
def submit_support_ticket(
    payload: SupportTicketCreate,
    x_spotterx_gym: Optional[int] = Header(default=None, alias="X-SpotterX-Gym"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return NotificationService(db).submit_support_ticket(
        user=user,
        gym_id=payload.gym_id,
        subject=payload.subject,
        message=payload.message,
        header_gym_id=x_spotterx_gym,
    )


@router.post("/support/{ticket_id}/reply", status_code=status.HTTP_201_CREATED)
def reply_to_support_ticket(
    ticket_id: int,
    payload: SupportReplyCreate,
    x_spotterx_gym: Optional[int] = Header(default=None, alias="X-SpotterX-Gym"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return NotificationService(db).reply_to_support_ticket(
        user=user,
        ticket_id=ticket_id,
        reply=payload.reply,
        header_gym_id=x_spotterx_gym,
    )