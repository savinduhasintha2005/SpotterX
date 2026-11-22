"""Coach directory queries always include the authenticated gym."""
from Backend.models import User, MemberProfile


def directory_query(db, gym_id):
    return db.query(User).filter(User.gym_id == gym_id, User.role == "coach")


def find_in_gym(db, gym_id, coach_id, lock=False):
    query = directory_query(db, gym_id).filter(User.id == coach_id)
    if lock:
        query = query.with_for_update().populate_existing()
    return query.first()


def active_member_count(db, coach_id):
    return (
        db.query(MemberProfile)
        .join(User, User.id == MemberProfile.user_id)
        .filter(MemberProfile.coach_id == coach_id, User.is_active.is_(True))
        .count()
    )
