"""Scope notifications, coach schedule requests, and support conversations."""

from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.models import (
    GymApplication,
    MemberProfile,
    Notification,
    ScheduleRequest,
    SupportTicket,
    User,
)
from backend.repositories.common import row_dict


def notify(
    db: Session,
    user_id: int,
    title: str,
    message: str,
    kind: str = "info",
) -> Notification:
    """Store in-app notifications inside the caller's transaction."""
    notification = Notification(
        user_id=user_id,
        title=title[:100],
        message=message[:1500],
        kind=kind[:20],
        is_read=False,
    )
    db.add(notification)
    return notification


class NotificationService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_owned_notification_or_404(
        self, notification_id: int, user_id: int
    ) -> Notification:
        notif = (
            self.db.query(Notification)
            .filter(Notification.id == notification_id)
            .first()
        )
        if not notif:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Notification not found.",
            )
        if getattr(notif, "user_id", None) != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not allowed to access another user's notification.",
            )
        return notif

    def get_unread_summary(self, *, user: User) -> dict[str, int]:
        unread_count = (
            self.db.query(Notification)
            .filter(
                Notification.user_id == user.id,
                Notification.is_read.is_(False),
            )
            .count()
        )
        return {"unread": unread_count, "unread_count": unread_count}

    def list_notifications(
        self,
        *,
        user: User,
        unread_only: bool = False,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        query = self.db.query(Notification).filter(Notification.user_id == user.id)
        if unread_only:
            query = query.filter(Notification.is_read.is_(False))

        items = (
            query.order_by(Notification.created_at.desc(), Notification.id.desc())
            .limit(limit)
            .all()
        )
        return [row_dict(item) for item in items]

    def mark_read(self, *, user: User, notification_id: int) -> dict[str, Any]:
        notif = self.get_owned_notification_or_404(notification_id, user.id)
        if not getattr(notif, "is_read", False):
            notif.is_read = True
            self.db.commit()
            self.db.refresh(notif)
        return row_dict(notif)

    def mark_all_read(self, *, user: User) -> dict[str, int]:
        updated = (
            self.db.query(Notification)
            .filter(
                Notification.user_id == user.id,
                Notification.is_read.is_(False),
            )
            .update({"is_read": True}, synchronize_session=False)
        )
        self.db.commit()
        return {"marked_read": int(updated or 0), "unread": 0, "unread_count": 0}

    def schedule_requests(self, user: User, limit: int, offset: int):
        query = self.db.query(ScheduleRequest).filter(ScheduleRequest.gym_id == user.gym_id)
        if user.role == "member":
            query = query.filter(ScheduleRequest.member_id == user.id)
        elif user.role == "coach":
            query = query.filter(ScheduleRequest.coach_id == user.id)
        rows = (
            query.order_by(ScheduleRequest.created_at.desc(), ScheduleRequest.id.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        account_ids = {account_id for row in rows for account_id in (row.member_id, row.coach_id)}
        names = dict(self.db.query(User.id, User.name).filter(User.id.in_(account_ids)).all())
        return {
            "items": [
                {
                    **row_dict(row),
                    "member_name": names.get(row.member_id, ""),
                    "coach_name": names.get(row.coach_id, ""),
                }
                for row in rows
            ],
            "total": query.count(),
        }

    def create_schedule_request(self, *, user, coach_id, gym_id, goal, days_per_week, notes):
        if gym_id != user.gym_id:
            raise HTTPException(403, "Schedule request gym does not match your branch.")
        profile = (
            self.db.query(MemberProfile)
            .filter(MemberProfile.user_id == user.id)
            .with_for_update()
            .one_or_none()
        )
        coach = self.db.get(User, coach_id)
        if (
            profile is None
            or profile.coach_id != coach_id
            or coach is None
            or coach.gym_id != user.gym_id
            or coach.role != "coach"
            or not coach.is_active
        ):
            raise HTTPException(403, "Send your request to your assigned active coach.")
        existing = self.db.query(ScheduleRequest).filter_by(
            member_id=user.id, gym_id=user.gym_id, status="pending"
        ).first()
        if existing is not None:
            raise HTTPException(409, "Your coach already has a pending schedule request.")
        request = ScheduleRequest(
            member_id=user.id, coach_id=coach.id, gym_id=gym_id,
            goal=goal, days_per_week=days_per_week, notes=notes, status="pending",
        )
        self.db.add(request)
        details = f"{user.name} requested {goal} ({days_per_week} days/week)."
        notification = notify(
            self.db, coach.id, "New schedule request",
            details + (f" {notes}" if notes else ""), kind="schedule",
        )
        self.db.commit()
        return {"schedule_request": row_dict(request), "notification": row_dict(notification)}

    def decide_schedule_request(self, user, request_id, decision):
        request = (
            self.db.query(ScheduleRequest)
            .filter_by(id=request_id, gym_id=user.gym_id, coach_id=user.id)
            .with_for_update()
            .one_or_none()
        )
        if request is None:
            raise HTTPException(404, "Schedule request not found.")
        if request.status != "pending":
            if request.status == decision:
                return row_dict(request)
            raise HTTPException(409, "This schedule request already has a decision.")
        request.status = decision
        notify(
            self.db, request.member_id, f"Schedule request {decision}",
            f"{user.name} {decision} your request for {request.goal}.", kind="schedule",
        )
        self.db.commit()
        return row_dict(request)

    def support_query(self, user):
        query = self.db.query(SupportTicket)
        if user.role == "platform_admin":
            return query
        if user.gym_id is None:
            raise HTTPException(403, "Set up your gym first.")
        query = query.filter(SupportTicket.gym_id == user.gym_id)
        if user.role != "owner":
            query = query.filter(SupportTicket.user_id == user.id)
        return query

    def support_tickets(self, user, limit, offset):
        query = self.support_query(user).join(User, User.id == SupportTicket.user_id)
        rows = (
            query.add_columns(User.name)
            .order_by(SupportTicket.created_at.desc(), SupportTicket.id.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return {
            "items": [{**row_dict(ticket), "requester_name": name} for ticket, name in rows],
            "total": query.count(),
        }

    def submit_support_ticket(self, *, user, gym_id, subject, message):
        if gym_id != user.gym_id:
            raise HTTPException(403, "Support ticket gym does not match your branch.")
        ticket = SupportTicket(user_id=user.id, gym_id=gym_id, subject=subject, message=message)
        self.db.add(ticket)
        # The owner may currently be using a different branch.
        owner_id = (
            self.db.query(GymApplication.owner_id).filter_by(gym_id=gym_id).scalar()
        )
        if owner_id is None:
            owner_id = (
                self.db.query(User.id)
                .filter_by(gym_id=gym_id, role="owner", is_active=True)
                .order_by(User.id)
                .limit(1)
                .scalar()
            )
        notification = notify(
            self.db, owner_id or user.id, f"Support Ticket: {subject}", message, kind="support",
        )
        self.db.commit()
        return {"ticket": row_dict(ticket), "notification": row_dict(notification)}

    def reply_to_support_ticket(self, *, user, ticket_id, reply):
        if user.role not in ("owner", "platform_admin"):
            raise HTTPException(403, "Only the gym owner or platform administrator can reply.")
        ticket = (
            self.support_query(user).filter(SupportTicket.id == ticket_id)
            .with_for_update()
            .one_or_none()
        )
        if ticket is None:
            raise HTTPException(404, "Support ticket not found.")
        if ticket.reply == reply:
            return {"ticket": row_dict(ticket), "notification": None}
        ticket.reply = reply
        ticket.status = "answered"
        notification = notify(
            self.db, ticket.user_id, f"Support Reply: {ticket.subject}", reply, kind="support",
        )
        self.db.commit()
        return {"ticket": row_dict(ticket), "notification": row_dict(notification)}
