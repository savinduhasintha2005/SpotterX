"""Role-scoped dashboard aggregates with constant O(1) query budgets."""

from datetime import date, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import and_, case, extract, func, select
from sqlalchemy.orm import Session

from backend.models import (
    Attendance,
    MemberProfile,
    Payment,
    ScheduleRequest,
    User,
    WorkoutPlan,
    WorkoutSession,
)
from backend.schemas.DashboardSchema import (
    ChartPoint,
    DashboardResponse,
    RecentPaymentItem,
    UpcomingWorkoutItem,
)
from backend.services.MemberService import member_data_many
from backend.time import today

_MONTH_NAMES = (
    "",
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


def _shift_month(anchor: date, delta_months: int) -> date:
    """Return the first day of the month shifted by delta_months from anchor."""
    month_index = (anchor.year * 12 + (anchor.month - 1)) + delta_months
    year, zero_month = divmod(month_index, 12)
    return date(year, zero_month + 1, 1)


def _build_weekly_attendance(
    db: Session,
    base_filter,
    current_day: date,
) -> list[ChartPoint]:
    week_start = current_day - timedelta(days=6)
    rows = db.execute(
        select(Attendance.visit_date, func.count(Attendance.id))
        .where(*base_filter, Attendance.visit_date.between(week_start, current_day))
        .group_by(Attendance.visit_date)
    ).all()
    counts_by_day = {visit_date: int(count) for visit_date, count in rows}
    points = []
    for offset in range(7):
        day = week_start + timedelta(days=offset)
        points.append(
            ChartPoint(
                label=day.strftime("%a"),
                value=counts_by_day.get(day, 0),
                date=day.isoformat(),
            )
        )
    return points


def owner_revenue(
    db: Session,
    actor: User,
    start_date: date,
    end_date: date,
) -> Decimal:
    """Return recorded payment total for the owner's selected gym and date window."""
    if actor.role != "owner":
        raise HTTPException(403, "Only the gym owner can access branch revenue.")
    statement = select(func.sum(Payment.amount)).where(
        Payment.gym_id == actor.gym_id,
        Payment.paid_on.between(start_date, end_date),
    )
    total = db.execute(statement).scalar_one()
    return Decimal(total) if total is not None else Decimal("0.00")


def _owner_dashboard(
    db: Session,
    actor: User,
    current_day: date,
    month_start: date,
) -> DashboardResponse:
    user_counts = db.execute(
        select(
            func.count(User.id).label("total_members"),
            func.count(case((User.is_active.is_(True), 1))).label("active_members"),
        ).where(User.gym_id == actor.gym_id, User.role == "member")
    ).one()

    paid_subquery = (
        select(Payment.member_id)
        .where(
            Payment.gym_id == actor.gym_id,
            Payment.period_start <= current_day,
            Payment.period_end >= current_day,
        )
        .distinct()
        .subquery()
    )

    billing_counts = db.execute(
        select(
            func.count(
                case((MemberProfile.renewal_date < current_day, 1))
            ).label("expired_members"),
            func.count(case((paid_subquery.c.member_id.is_(None), 1))).label(
                "unpaid_members"
            ),
        )
        .select_from(User)
        .join(MemberProfile, MemberProfile.user_id == User.id)
        .outerjoin(paid_subquery, paid_subquery.c.member_id == User.id)
        .where(
            User.gym_id == actor.gym_id,
            User.role == "member",
            User.is_active.is_(True),
        )
    ).one()

    today_visits = db.execute(
        select(func.count(Attendance.id)).where(
            Attendance.gym_id == actor.gym_id,
            Attendance.visit_date == current_day,
        )
    ).scalar_one()

    monthly_rev = owner_revenue(db, actor, month_start, current_day)

    six_months_start = _shift_month(current_day, -5)
    monthly_rows = db.execute(
        select(
            extract("year", Payment.paid_on).label("yr"),
            extract("month", Payment.paid_on).label("mo"),
            func.sum(Payment.amount).label("total"),
        )
        .where(
            Payment.gym_id == actor.gym_id,
            Payment.paid_on.between(six_months_start, current_day),
        )
        .group_by("yr", "mo")
    ).all()
    totals_by_month = {
        (int(row.yr), int(row.mo)): float(row.total or 0) for row in monthly_rows
    }
    revenue_history = []
    for delta in range(-5, 1):
        m_start = _shift_month(current_day, delta)
        revenue_history.append(
            ChartPoint(
                label=_MONTH_NAMES[m_start.month],
                value=totals_by_month.get((m_start.year, m_start.month), 0.0),
                date=m_start.isoformat(),
            )
        )

    recent_payment_rows = db.execute(
        select(Payment, User.name, User.avatar_seed)
        .join(User, User.id == Payment.member_id)
        .where(Payment.gym_id == actor.gym_id)
        .order_by(Payment.paid_on.desc(), Payment.id.desc())
        .limit(5)
    ).all()
    recent_payments = [
        RecentPaymentItem(
            id=payment.id,
            member_id=payment.member_id,
            member_name=member_name,
            member_avatar_seed=avatar_seed or "",
            amount=float(payment.amount),
            paid_on=payment.paid_on,
            period_start=payment.period_start,
            period_end=payment.period_end,
            method=payment.method,
            reference=payment.reference or "",
            receipt_number=f"SX-{payment.id:05d}",
        )
        for payment, member_name, avatar_seed in recent_payment_rows
    ]

    recent_owner_accounts = (
        db.query(User)
        .join(MemberProfile, MemberProfile.user_id == User.id)
        .filter(User.gym_id == actor.gym_id, User.role == "member")
        .order_by(User.joined_on.desc(), User.id.desc())
        .limit(5)
        .all()
    )
    recent_members = member_data_many(db, recent_owner_accounts)

    total_m = int(user_counts.total_members or 0)
    active_m = int(user_counts.active_members or 0)
    unpaid_m = int(billing_counts.unpaid_members or 0)
    expired_m = int(billing_counts.expired_members or 0)

    return DashboardResponse(
        member_profile=None,
        metrics={
            "total_members": total_m,
            "active_members": active_m,
            "paid_members": max(0, active_m - unpaid_m),
            "monthly_revenue": float(monthly_rev),
            "today_visits": int(today_visits or 0),
            "unpaid_members": unpaid_m,
            "expired_members": expired_m,
        },
        weekly_attendance=[],
        revenue_history=revenue_history,
        recent_payments=recent_payments,
        recent_members=recent_members,
        upcoming_workouts=[],
    )


def _coach_dashboard(
    db: Session,
    actor: User,
    current_day: date,
    month_start: date,
) -> DashboardResponse:
    recent_start = current_day - timedelta(days=29)

    roster_filter = (
        User.gym_id == actor.gym_id,
        User.role == "member",
        User.is_active.is_(True),
        MemberProfile.coach_id == actor.id,
    )

    active_members = db.execute(
        select(func.count(User.id))
        .select_from(User)
        .join(MemberProfile, MemberProfile.user_id == User.id)
        .where(*roster_filter)
    ).scalar_one()

    workout_stats = db.execute(
        select(
            func.count(
                case(
                    (
                        and_(
                            WorkoutSession.session_date.between(
                                month_start, current_day
                            ),
                            WorkoutSession.completed_at.is_not(None),
                        ),
                        1,
                    )
                )
            ).label("completed_month"),
            func.count(
                case(
                    (
                        and_(
                            WorkoutSession.session_date.between(
                                recent_start, current_day
                            ),
                            WorkoutSession.completed_at.is_not(None),
                        ),
                        1,
                    )
                )
            ).label("completed_30d"),
        )
        .select_from(WorkoutSession)
        .join(MemberProfile, MemberProfile.user_id == WorkoutSession.member_id)
        .join(User, User.id == MemberProfile.user_id)
        .where(*roster_filter)
    ).one()

    planned_30d = db.execute(
        select(func.count(WorkoutPlan.id))
        .select_from(WorkoutPlan)
        .join(MemberProfile, MemberProfile.user_id == WorkoutPlan.member_id)
        .join(User, User.id == MemberProfile.user_id)
        .where(
            *roster_filter,
            WorkoutPlan.gym_id == actor.gym_id,
            WorkoutPlan.scheduled_date.between(recent_start, current_day),
        )
    ).scalar_one()

    consistency = (
        min(100, round((workout_stats.completed_30d or 0) / planned_30d * 100))
        if planned_30d
        else 0
    )

    pending_requests = db.execute(
        select(func.count(ScheduleRequest.id)).where(
            ScheduleRequest.gym_id == actor.gym_id,
            ScheduleRequest.coach_id == actor.id,
            ScheduleRequest.status == "pending",
        )
    ).scalar_one()

    roster_member_subquery = (
        select(User.id)
        .join(MemberProfile, MemberProfile.user_id == User.id)
        .where(*roster_filter)
    )
    weekly_attendance = _build_weekly_attendance(
        db,
        (
            Attendance.gym_id == actor.gym_id,
            Attendance.member_id.in_(roster_member_subquery),
        ),
        current_day,
    )

    recent_accounts = (
        db.query(User)
        .join(MemberProfile, MemberProfile.user_id == User.id)
        .filter(*roster_filter)
        .order_by(User.joined_on.desc(), User.id.desc())
        .limit(5)
        .all()
    )
    recent_members = member_data_many(db, recent_accounts)

    coach_paid_subquery = (
        select(Payment.member_id)
        .where(
            Payment.gym_id == actor.gym_id,
            Payment.period_start <= current_day,
            Payment.period_end >= current_day,
        )
        .distinct()
        .subquery()
    )
    coach_billing = db.execute(
        select(
            func.count(
                case((MemberProfile.renewal_date < current_day, 1))
            ).label("expired_members"),
            func.count(case((coach_paid_subquery.c.member_id.is_(None), 1))).label(
                "unpaid_members"
            ),
        )
        .select_from(User)
        .join(MemberProfile, MemberProfile.user_id == User.id)
        .outerjoin(coach_paid_subquery, coach_paid_subquery.c.member_id == User.id)
        .where(*roster_filter)
    ).one()

    coach_upcoming_rows = db.execute(
        select(WorkoutPlan, User.name, User.avatar_seed)
        .join(User, User.id == WorkoutPlan.member_id)
        .join(MemberProfile, MemberProfile.user_id == User.id)
        .where(
            *roster_filter,
            WorkoutPlan.gym_id == actor.gym_id,
            WorkoutPlan.scheduled_date >= current_day,
        )
        .order_by(WorkoutPlan.scheduled_date.asc(), WorkoutPlan.id.asc())
        .limit(5)
    ).all()
    coach_upcoming_workouts = [
        UpcomingWorkoutItem(
            id=plan.id,
            member_id=plan.member_id,
            member_name=member_name,
            member_avatar_seed=avatar_seed or "",
            coach_name=actor.name,
            title=plan.title,
            category=plan.category,
            scheduled_date=plan.scheduled_date,
            duration_minutes=plan.duration_minutes,
            notes=plan.notes or "",
        )
        for plan, member_name, avatar_seed in coach_upcoming_rows
    ]

    coach_total = int(active_members or 0)
    coach_unpaid = int(coach_billing.unpaid_members or 0)
    coach_expired = int(coach_billing.expired_members or 0)

    return DashboardResponse(
        member_profile=None,
        metrics={
            "active_members": coach_total,
            "total_members": coach_total,
            "paid_members": max(0, coach_total - coach_unpaid),
            "unpaid_members": coach_unpaid,
            "expired_members": coach_expired,
            "completed_workouts": int(workout_stats.completed_month or 0),
            "consistency": int(consistency),
            "pending_requests": int(pending_requests or 0),
        },
        weekly_attendance=weekly_attendance,
        revenue_history=[],
        recent_payments=[],
        recent_members=recent_members,
        upcoming_workouts=coach_upcoming_workouts,
    )


def _member_streak(db: Session, member_id: int, current_day: date) -> int:
    completed_dates = (
        db.execute(
            select(WorkoutSession.session_date)
            .where(
                WorkoutSession.member_id == member_id,
                WorkoutSession.session_date <= current_day,
                WorkoutSession.completed_at.is_not(None),
            )
            .distinct()
            .order_by(WorkoutSession.session_date.desc())
            .limit(60)
        )
        .scalars()
        .all()
    )
    if not completed_dates:
        return 0
    date_set = set(completed_dates)
    cursor = current_day if current_day in date_set else current_day - timedelta(days=1)
    streak = 0
    while cursor in date_set:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def _member_dashboard(
    db: Session,
    actor: User,
    current_day: date,
    month_start: date,
) -> DashboardResponse:
    recent_start = current_day - timedelta(days=29)

    has_profile = (
        db.execute(
            select(MemberProfile.user_id).where(MemberProfile.user_id == actor.id)
        ).scalar_one_or_none()
        is not None
    )
    member_profile = member_data_many(db, [actor])[0] if has_profile else None

    monthly_visits = db.execute(
        select(func.count(Attendance.id)).where(
            Attendance.gym_id == actor.gym_id,
            Attendance.member_id == actor.id,
            Attendance.visit_date.between(month_start, current_day),
        )
    ).scalar_one()

    workout_stats = db.execute(
        select(
            func.count(
                case(
                    (
                        and_(
                            WorkoutSession.session_date.between(
                                month_start, current_day
                            ),
                            WorkoutSession.completed_at.is_not(None),
                        ),
                        1,
                    )
                )
            ).label("completed_month"),
            func.count(
                case(
                    (
                        and_(
                            WorkoutSession.session_date.between(
                                recent_start, current_day
                            ),
                            WorkoutSession.completed_at.is_not(None),
                        ),
                        1,
                    )
                )
            ).label("completed_30d"),
        ).where(WorkoutSession.member_id == actor.id)
    ).one()

    planned_30d = db.execute(
        select(func.count(WorkoutPlan.id)).where(
            WorkoutPlan.gym_id == actor.gym_id,
            WorkoutPlan.member_id == actor.id,
            WorkoutPlan.scheduled_date.between(recent_start, current_day),
        )
    ).scalar_one()

    consistency = (
        min(100, round((workout_stats.completed_30d or 0) / planned_30d * 100))
        if planned_30d
        else 0
    )

    streak = _member_streak(db, actor.id, current_day)

    weekly_attendance = _build_weekly_attendance(
        db,
        (Attendance.gym_id == actor.gym_id, Attendance.member_id == actor.id),
        current_day,
    )

    upcoming_rows = db.execute(
        select(WorkoutPlan, User.name)
        .join(User, User.id == WorkoutPlan.coach_id)
        .where(
            WorkoutPlan.gym_id == actor.gym_id,
            WorkoutPlan.member_id == actor.id,
            WorkoutPlan.scheduled_date >= current_day,
        )
        .order_by(WorkoutPlan.scheduled_date.asc(), WorkoutPlan.id.asc())
        .limit(5)
    ).all()
    upcoming_workouts = [
        UpcomingWorkoutItem(
            id=plan.id,
            member_id=plan.member_id,
            member_name=actor.name,
            member_avatar_seed=actor.avatar_seed or "",
            coach_name=coach_name,
            title=plan.title,
            category=plan.category,
            scheduled_date=plan.scheduled_date,
            duration_minutes=plan.duration_minutes,
            notes=plan.notes or "",
        )
        for plan, coach_name in upcoming_rows
    ]

    checked_in_today = (
        db.execute(
            select(Attendance.id).where(
                Attendance.gym_id == actor.gym_id,
                Attendance.member_id == actor.id,
                Attendance.visit_date == current_day,
            )
        ).scalar_one_or_none()
        is not None
    )

    return DashboardResponse(
        member_profile=member_profile,
        metrics={
            "monthly_visits": int(monthly_visits or 0),
            "completed_workouts": int(workout_stats.completed_month or 0),
            "streak": int(streak),
            "consistency": int(consistency),
            "checked_in": 1 if checked_in_today else 0,
        },
        weekly_attendance=weekly_attendance,
        revenue_history=[],
        recent_payments=[],
        recent_members=[],
        upcoming_workouts=upcoming_workouts,
    )


def summary(db: Session, actor: User) -> DashboardResponse:
    """Return a strictly role-scoped dashboard payload for the authenticated actor."""
    current_day = today()
    month_start = current_day.replace(day=1)
    if actor.role == "owner":
        return _owner_dashboard(db, actor, current_day, month_start)
    if actor.role == "coach":
        return _coach_dashboard(db, actor, current_day, month_start)
    if actor.role == "member":
        return _member_dashboard(db, actor, current_day, month_start)
    raise HTTPException(403, "Dashboard is only available for gym accounts.")
