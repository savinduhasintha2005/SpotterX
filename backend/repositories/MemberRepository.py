"""Explicit gym and roster filters prevent another gym's data leaking."""

from sqlalchemy import func, select, or_
from Backend.models import User, MemberProfile, Payment, WorkoutPlan, WorkoutSession
from Backend.time import today
from datetime import timedelta


def directory_query(db, actor):
    query = db.query(User).join(MemberProfile, MemberProfile.user_id == User.id)
    query = query.filter(User.gym_id == actor.gym_id, User.role == "member")
    if actor.role == "coach":
        query = query.filter(
            MemberProfile.coach_id == actor.id, User.is_active.is_(True)
        )
    if actor.role == "member":
        query = query.filter(User.id == actor.id)
    return query


def filter_directory(query, actor, search="", status="all"):
    if search:
        query = query.filter(or_(User.name.ilike("%" + search + "%"), User.email.ilike("%" + search + "%")))
    if status in ("active", "inactive"):
        query = query.filter(User.is_active.is_(status == "active"))
    elif status == "review":
        current = today()
        if actor.role == "owner":
            paid = select(Payment.id).where(
                Payment.member_id == User.id, Payment.period_start <= current, Payment.period_end >= current
            ).correlate(User).exists()
            query = query.filter(or_(MemberProfile.renewal_date < current, ~paid))
        else:
            start = current - timedelta(days=29)
            planned = select(func.count(WorkoutPlan.id)).where(
                WorkoutPlan.member_id == User.id, WorkoutPlan.scheduled_date.between(start, current)
            ).correlate(User).scalar_subquery()
            finished = select(func.count(WorkoutSession.id)).where(
                WorkoutSession.member_id == User.id, WorkoutSession.session_date.between(start, current),
                WorkoutSession.completed_at.is_not(None)
            ).correlate(User).scalar_subquery()
            query = query.filter(or_(planned == 0, 100.0 * finished / func.nullif(planned, 0) < 69.5))
    return query
