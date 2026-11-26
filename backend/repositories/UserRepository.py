from Backend.models import User


def find_by_id(db, user_id):
    return db.get(User, user_id)


def active_gym_accounts(db, gym_id, role):
    return db.query(User).filter(
        User.gym_id == gym_id, User.role == role, User.is_active.is_(True)
    )