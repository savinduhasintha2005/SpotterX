"""Account lookups used by registration and sign in."""

from backend.models import User


def find_by_email(db, email):
    return db.query(User).filter(User.email == email.lower()).first()
