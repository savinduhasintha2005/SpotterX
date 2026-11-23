from fastapi import HTTPException
from sqlalchemy import func

from Backend.dependencies import accessible_member
from Backend.models import (
    FitnessProgress,
    Gym,
    MemberProfile,
    MembershipPlan,
    Payment,
    ScheduleRequest,
    User,
)
from Backend.repositories.common import save_changes, row_dict
from Backend.repositories import MemberRepository as repository
from Backend.time import today
from Backend.services.AuthenticationService import add_account
from Backend.services.NotificationService import notify

def check_capacity(db, gym_id):
    # PostgreSQL locks the gym row until this transaction finishes. Two requests
    # cannot both claim the last available membership slot.
    gym = db.query(Gym).filter(Gym.id == gym_id).with_for_update().one()
    active_count = (
        db.query(User)
        .filter(User.gym_id == gym_id, User.role == "member", User.is_active.is_(True))
        .count()
    )
    if active_count >= gym.member_limit:
        raise HTTPException(
            409,
            "Your subscription supports up to "
            + str(gym.member_limit)
            + " active members. Upgrade your platform plan to add more.",
        )


def validate_assignment(
    db, actor, coach_id, plan_id, current_plan_id=None, allow_inactive_coach=False
):
    selected_coach = (
        db.query(User)
        .filter(
            User.id == coach_id,
            User.gym_id == actor.gym_id,
            User.role == "coach",
        )
        .with_for_update()
        .populate_existing()
        .first()
    )
    plan = (
        db.query(MembershipPlan)
        .filter(
            MembershipPlan.id == plan_id,
            MembershipPlan.gym_id == actor.gym_id,
        )
        .first()
    )
    # Retiring a plan stops new assignments. Existing members may keep it.
    plan_allowed = plan is not None and (plan.is_active or plan.id == current_plan_id)
    if (
        selected_coach is None
        or (not selected_coach.is_active and not allow_inactive_coach)
        or not plan_allowed
    ):
        raise HTTPException(
            422, "Select an active coach and membership plan from your gym."
        )


def member_data_many(db, accounts):
    if not accounts:
        return []

    member_ids = [account.id for account in accounts]
    current_day = today()
    rows = (
        db.query(MemberProfile, User.name, MembershipPlan.name, MembershipPlan.price)
        .select_from(MemberProfile)
        .join(User, User.id == MemberProfile.coach_id)
        .join(MembershipPlan, MembershipPlan.id == MemberProfile.membership_plan_id)
        .filter(MemberProfile.user_id.in_(member_ids))
        .all()
    )

    profiles = {row[0].user_id: row for row in rows}
    results = []

    for account in accounts:
        profile, coach_name, plan_name, plan_price = profiles[account.id]
        result = row_dict(account)
        result.update(row_dict(profile))
        result.update(
            {
                "coach_name": coach_name,
                "plan_name": plan_name,
                "plan_price": float(plan_price),
                "bmi": round(profile.weight_kg / ((profile.height_cm / 100) ** 2), 1),
                "membership_status": (
                    "active" if profile.renewal_date >= current_day else "expired"
                ),
            }
        )
        results.append(result)

    return results


def member_data(db, account):
    return member_data_many(db, [account])[0]

def list_members(db, actor, search, limit, offset, status="all"):
    query = repository.filter_directory(
        repository.directory_query(db, actor), actor, search, status
    )
    total = query.count()
    accounts = query.order_by(User.name, User.id).offset(offset).limit(limit).all()
    return {"items": member_data_many(db, accounts), "total": total}


def member_options(db, actor, limit, offset):
    # Selectors need names and billing defaults, not eight progress aggregates.
    last_payment = (
        db.query(
            Payment.member_id, func.max(Payment.period_end).label("last_period_end")
        )
        .filter(Payment.gym_id == actor.gym_id)
        .group_by(Payment.member_id)
        .subquery()
    )
    query = repository.directory_query(db, actor)
    total = query.count()
    rows = (
        query.with_entities(
            User.id,
            User.name,
            MemberProfile.fitness_goal,
            MemberProfile.membership_plan_id,
            MembershipPlan.name.label("plan_name"),
            MemberProfile.renewal_date,
            MembershipPlan.price.label("plan_price"),
            MembershipPlan.duration_days,
            last_payment.c.last_period_end,
        )
        .join(MembershipPlan, MembershipPlan.id == MemberProfile.membership_plan_id)
        .outerjoin(last_payment, last_payment.c.member_id == User.id)
        .order_by(User.name, User.id)
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {"items": [dict(row._mapping) for row in rows], "total": total}


def create_member(db, actor, form):
    if actor.role not in ("owner", "coach"):
        raise HTTPException(403, "Only an owner or coach can create members.")
    if actor.role == "coach" and form.coach_id != actor.id:
        raise HTTPException(403, "New members must be assigned to your own roster.")
    check_capacity(db, actor.gym_id)
    validate_assignment(db, actor, form.coach_id, form.membership_plan_id)
    account = add_account(
        db, form.name, form.email, form.password, "member", actor.gym_id, form.phone
    )
    profile = MemberProfile(
        user_id=account.id,
        **form.model_dump(exclude={"name", "email", "password", "phone"})
    )
    db.add(profile)
    db.add(
        FitnessProgress(
            member_id=account.id,
            weight_kg=form.weight_kg,
            height_cm=form.height_cm,
            notes="Starting measurement",
        )
    )
    notify(
        db,
        account.id,
        "Welcome to SpotterX!",
        "Your fitness journey starts here. Your coach will help you take the next step.",
    )
    notify(
        db,
        form.coach_id,
        "A new member on your team",
        form.name + " has been assigned to you.",
    )
    save_changes(db)
    return member_data(db, account)


def update_member(db, actor, member_id, form):
    account, profile = accessible_member(db, actor, member_id)
    db.query(MemberProfile).filter(
        MemberProfile.user_id == member_id
    ).with_for_update().populate_existing().one()
    if form.is_active and not account.is_active:
        check_capacity(db, actor.gym_id)
    validate_assignment(
        db,
        actor,
        form.coach_id,
        form.membership_plan_id,
        profile.membership_plan_id,
        allow_inactive_coach=not form.is_active and form.coach_id == profile.coach_id,
    )
    old_coach_id = profile.coach_id
    measurement_changed = (
        profile.weight_kg != form.weight_kg or profile.height_cm != form.height_cm
    )
    account.name = form.name
    account.phone = form.phone
    account.is_active = form.is_active
    for key, value in form.model_dump(exclude={"name", "phone", "is_active"}).items():
        setattr(profile, key, value)
    if measurement_changed:
        measurement = (
            db.query(FitnessProgress)
            .filter(
                FitnessProgress.member_id == member_id,
                FitnessProgress.recorded_on == today(),
            )
            .first()
        )
        if measurement is None:
            measurement = FitnessProgress(
                member_id=member_id,
                recorded_on=today(),
                notes="Profile measurement update",
            )
            db.add(measurement)
        measurement.weight_kg = form.weight_kg
        measurement.height_cm = form.height_cm
    if old_coach_id != form.coach_id:
        db.query(ScheduleRequest).filter(
            ScheduleRequest.member_id == member_id, ScheduleRequest.status == "pending"
        ).update({ScheduleRequest.coach_id: form.coach_id})
        notify(
            db, form.coach_id, "Member assigned", form.name + " is now on your roster."
        )
    save_changes(db)
    return member_data(db, account)