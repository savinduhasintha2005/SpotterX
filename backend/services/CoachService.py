"""Manage coach accounts and their roster sizes."""
from fastapi import HTTPException
from sqlalchemy import func
from backend.models import User, CoachProfile, MemberProfile
from backend.repositories import CoachRepository as repository
from backend.repositories.common import row_dict, save_changes
from backend.services.AuthenticationService import add_account


def coach_data_many(db, users):
    if not users:
        return []
    coach_ids = [user.id for user in users]
    profiles = {
        profile.user_id: profile
        for profile in db.query(CoachProfile).filter(
            CoachProfile.user_id.in_(coach_ids)
        )
    }
    counts = dict(
        db.query(MemberProfile.coach_id, func.count(User.id))
        .join(User, User.id == MemberProfile.user_id)
        .filter(MemberProfile.coach_id.in_(coach_ids), User.is_active.is_(True))
        .group_by(MemberProfile.coach_id)
        .all()
    )
    results = []
    for user in users:
        data = row_dict(user)
        data.update(row_dict(profiles[user.id]))
        data["member_count"] = counts.get(user.id, 0)
        results.append(data)
    return results


def coach_data(db, user):
    return coach_data_many(db, [user])[0]


def get_coach(db, actor, coach_id, lock=False):
    user = repository.find_in_gym(db, actor.gym_id, coach_id, lock=lock)
    if user is None:
        raise HTTPException(404, "Coach not found.")
    return user


def create_coach(db, actor, form):
    from backend.models import GymSubscription
    from backend.services.PlatformService import lock_gym

    lock_gym(db, actor.gym_id)
    subscription = (
        db.query(GymSubscription).filter(GymSubscription.gym_id == actor.gym_id).one()
    )
    count = (
        repository.directory_query(db, actor.gym_id)
        .filter(User.is_active.is_(True))
        .count()
    )
    if count >= subscription.coach_limit:
        raise HTTPException(
            409, "Your platform plan's active coach limit has been reached."
        )
    user = add_account(
        db, form.name, form.email, form.password, "coach", actor.gym_id, form.phone
    )
    db.add(CoachProfile(user_id=user.id, specialty=form.specialty, bio=form.bio))
    save_changes(db)
    return coach_data(db, user)


def update_coach(db, actor, coach_id, form):
    from backend.models import GymSubscription
    from backend.services.PlatformService import lock_gym

    lock_gym(db, actor.gym_id)
    user = get_coach(db, actor, coach_id, lock=True)
    if form.is_active and not user.is_active:
        sub = (
            db.query(GymSubscription)
            .filter(GymSubscription.gym_id == actor.gym_id)
            .one()
        )
        if (
            repository.directory_query(db, actor.gym_id)
            .filter(User.is_active.is_(True))
            .count()
            >= sub.coach_limit
        ):
            raise HTTPException(
                409, "Your platform plan's active coach limit has been reached."
            )
    if not form.is_active and coach_data(db, user)["member_count"] > 0:
        raise HTTPException(
            409, "Reassign this coach's active members before deactivating the account."
        )
    user.name = form.name
    user.phone = form.phone
    user.is_active = form.is_active
    profile = db.get(CoachProfile, user.id)
    profile.specialty = form.specialty
    profile.bio = form.bio
    save_changes(db)
    return coach_data(db, user)
