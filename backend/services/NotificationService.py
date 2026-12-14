"""Store in-app notifications inside the caller's transaction."""

from backend.models import Notification


def notify(db, user_id, title, message, kind="info"):
    notification = Notification(
        user_id=user_id, title=title, message=message, kind=kind
    )
    db.add(notification)
    return notification
"""Service layer for scoped notifications, coach schedule requests, and support tickets."""

from typing import Any, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

import backend.models as models_pkg
from backend.models import Notification, User
from backend.repositories.common import row_dict

ScheduleRequestModel = getattr(models_pkg, "ScheduleRequest", None)
SupportTicketModel = getattr(models_pkg, "SupportTicket", None)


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

    def _resolve_gym_id(
        self, *, actor: User, requested_gym_id: Optional[int] = None
    ) -> Optional[int]:
        role = str(getattr(actor, "role", "")).lower()
        actor_gym_id = getattr(actor, "gym_id", None)
        if role == "platform_admin":
            return requested_gym_id if requested_gym_id is not None else actor_gym_id
        if (
            requested_gym_id is not None
            and actor_gym_id is not None
            and requested_gym_id != actor_gym_id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied for the selected gym branch.",
            )
        return requested_gym_id if requested_gym_id is not None else actor_gym_id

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

    def create_schedule_request(
        self,
        *,
        user: User,
        coach_id: int,
        gym_id: int,
        goal: str,
        days_per_week: int,
        notes: str = "",
        header_gym_id: Optional[int] = None,
    ) -> dict[str, Any]:
        scoped_gym_id = self._resolve_gym_id(
            actor=user, requested_gym_id=header_gym_id or gym_id
        )
        if scoped_gym_id is not None and scoped_gym_id != gym_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Schedule request gym does not match active gym scope.",
            )

        coach = self.db.query(User).filter(User.id == coach_id).first()
        if not coach:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Assigned coach not found.",
            )

        coach_role = str(getattr(coach, "role", "")).lower()
        if coach_role != "coach":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Target user is not a coach.",
            )

        coach_gym_id = getattr(coach, "gym_id", None)
        if coach_gym_id is not None and coach_gym_id != gym_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Coach does not belong to the selected gym.",
            )

        body_text = (
            f"Goal: {goal} ({days_per_week} days/week)"
            + (f" - {notes}" if notes else "")
        )

        req_record = None
        if ScheduleRequestModel is not None:
            req_record = ScheduleRequestModel(
                member_id=user.id,
                coach_id=coach.id,
                gym_id=gym_id,
                goal=goal,
                days_per_week=days_per_week,
                notes=notes or "",
                status="pending",
            )
            self.db.add(req_record)
            self.db.flush()

        notif = notify(
            self.db,
            user_id=coach.id,
            title="New Schedule Request",
            message=body_text,
            kind="schedule",
        )
        self.db.commit()
        if req_record is not None:
            self.db.refresh(req_record)
        self.db.refresh(notif)

        return {
            "schedule_request": row_dict(req_record)
            if req_record is not None
            else {
                "member_id": user.id,
                "coach_id": coach.id,
                "gym_id": gym_id,
                "goal": goal,
                "days_per_week": days_per_week,
                "notes": notes or "",
                "status": "pending",
            },
            "notification": row_dict(notif),
        }

    def submit_support_ticket(
        self,
        *,
        user: User,
        gym_id: int,
        subject: str,
        message: str,
        header_gym_id: Optional[int] = None,
    ) -> dict[str, Any]:
        scoped_gym_id = self._resolve_gym_id(
            actor=user, requested_gym_id=header_gym_id or gym_id
        )
        if scoped_gym_id is not None and scoped_gym_id != gym_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Support ticket gym does not match active gym scope.",
            )

        ticket_record = None
        if SupportTicketModel is not None:
            ticket_record = SupportTicketModel(
                user_id=user.id,
                gym_id=gym_id,
                subject=subject,
                message=message,
                status="open",
                reply="",
            )
            self.db.add(ticket_record)
            self.db.flush()

        # Notify gym owner/admin of that gym; fallback to submitter if no owner exists yet
        recipients = (
            self.db.query(User)
            .filter(
                User.gym_id == gym_id,
                User.role.in_(["owner", "admin"]),
                User.is_active.is_(True),
            )
            .all()
        )

        created_notifs: list[Notification] = []
        if recipients:
            for owner_user in recipients:
                created_notifs.append(
                    notify(
                        self.db,
                        user_id=owner_user.id,
                        title=f"Support Ticket: {subject}",
                        message=message,
                        kind="support",
                    )
                )
        else:
            created_notifs.append(
                notify(
                    self.db,
                    user_id=user.id,
                    title=f"Support Ticket: {subject}",
                    message=message,
                    kind="support",
                )
            )

        self.db.commit()
        if ticket_record is not None:
            self.db.refresh(ticket_record)
        for n in created_notifs:
            self.db.refresh(n)

        return {
            "ticket": row_dict(ticket_record)
            if ticket_record is not None
            else {
                "user_id": user.id,
                "gym_id": gym_id,
                "subject": subject,
                "message": message,
                "status": "open",
                "reply": "",
            },
            "notification": row_dict(created_notifs[0]),
        }

    def reply_to_support_ticket(
        self,
        *,
        user: User,
        ticket_id: int,
        reply: str,
        header_gym_id: Optional[int] = None,
    ) -> dict[str, Any]:
        role = str(getattr(user, "role", "")).lower()
        if role not in {"owner", "admin", "platform_admin"}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only owner or admin can reply to support tickets.",
            )

        scoped_gym_id = self._resolve_gym_id(actor=user, requested_gym_id=header_gym_id)

        if SupportTicketModel is not None:
            ticket = (
                self.db.query(SupportTicketModel)
                .filter(SupportTicketModel.id == ticket_id)
                .first()
            )
            if not ticket:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Support ticket not found.",
                )
            ticket_gym_id = getattr(ticket, "gym_id", None)
            if (
                role != "platform_admin"
                and scoped_gym_id is not None
                and ticket_gym_id is not None
                and ticket_gym_id != scoped_gym_id
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Cannot reply to a support ticket from another gym.",
                )

            ticket.reply = reply
            ticket.status = "answered"
            requester_id = ticket.user_id
            subject_text = getattr(ticket, "subject", "Support")
        else:
            support_notif = (
                self.db.query(Notification)
                .filter(Notification.id == ticket_id, Notification.kind == "support")
                .first()
            )
            if not support_notif:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Support ticket not found.",
                )
            requester_id = support_notif.user_id
            subject_text = support_notif.title or "Support"
            ticket = None

        notif = notify(
            self.db,
            user_id=requester_id,
            title=f"Support Reply: {subject_text}",
            message=reply,
            kind="support",
        )
        self.db.commit()
        if ticket is not None:
            self.db.refresh(ticket)
        self.db.refresh(notif)

        return {
            "ticket": row_dict(ticket)
            if ticket is not None
            else {"id": ticket_id, "status": "answered", "reply": reply},
            "notification": row_dict(notif),
        }