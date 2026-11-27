"""Gym lookups and row locks for atomic owner onboarding."""

from backend.models import Gym, User


def find_by_id(db, gym_id):
    return db.get(Gym, gym_id)


def lock_owner(db, owner_id):
    return (
        db.query(User)
        .filter(User.id == owner_id)
        .with_for_update()
        .populate_existing()
        .one()
    )
