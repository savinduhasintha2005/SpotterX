"""Routes for scoped notifications, coach schedule requests, and support tickets."""

from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import Field
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import coach, get_current_user, gym_context, gym_user, member
from backend.models import User
from backend.schemas.common import FormSchema
from backend.services.NotificationService import NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications"])


class ScheduleRequestCreate(FormSchema):
    coach_id: int = Field(..., gt=0)
    gym_id: int = Field(..., gt=0)
    goal: str = Field(..., min_length=1, max_length=100)
    days_per_week: int = Field(..., ge=1, le=7)
    notes: str = Field(default="", max_length=1000)


class SupportTicketCreate(FormSchema):
    gym_id: int = Field(..., gt=0)
    subject: str = Field(..., min_length=1, max_length=100)
    message: str = Field(..., min_length=1, max_length=2000)


class SupportReplyCreate(FormSchema):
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


@router.get("/schedule-requests")
def list_schedule_requests(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(gym_user),
    db: Session = Depends(get_db),
):
    return NotificationService(db).schedule_requests(user, limit, offset)


@router.post("/schedule-requests", status_code=status.HTTP_201_CREATED)
def create_schedule_request(
    payload: ScheduleRequestCreate,
    user: User = Depends(member),
    db: Session = Depends(get_db),
):
    return NotificationService(db).create_schedule_request(user=user, **payload.model_dump())


class ScheduleRequestDecision(FormSchema):
    status: Literal["accepted", "declined"]


@router.patch("/schedule-requests/{request_id}")
def decide_schedule_request(
    request_id: int,
    payload: ScheduleRequestDecision,
    user: User = Depends(coach),
    db: Session = Depends(get_db),
):
    return NotificationService(db).decide_schedule_request(user, request_id, payload.status)


def support_user(request: Request, user: User = Depends(get_current_user)):
    if user.role == "platform_admin":
        return user
    return gym_context(request, user)


@router.get("/support")
def list_support_tickets(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(support_user),
    db: Session = Depends(get_db),
):
    return NotificationService(db).support_tickets(user, limit, offset)


@router.post("/support", status_code=status.HTTP_201_CREATED)
def submit_support_ticket(
    payload: SupportTicketCreate,
    user: User = Depends(gym_context),
    db: Session = Depends(get_db),
):
    return NotificationService(db).submit_support_ticket(user=user, **payload.model_dump())


@router.post("/support/{ticket_id}/reply", status_code=status.HTTP_201_CREATED)
def reply_to_support_ticket(
    ticket_id: int,
    payload: SupportReplyCreate,
    user: User = Depends(support_user),
    db: Session = Depends(get_db),
):
    return NotificationService(db).reply_to_support_ticket(
        user=user, ticket_id=ticket_id, reply=payload.reply
    )
