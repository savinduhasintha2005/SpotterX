"""Create accounts, check credentials and issue signed tokens."""

from fastapi import HTTPException
from Backend.models import User
from Backend.repositories import AuthenticationRepository as repository
from Backend.repositories.common import row_dict, save_changes
from Backend.security import hash_password, verify_password, create_token
from Backend.services.PlatformService import account_data

# A missing email still performs a password hash check to limit account-enumeration timing differences.
DUMMY_HASH = hash_password("not-an-account-password-12345")


class AuthenticationService:
    def password_hashing(self, password: str) -> str:
        # Keep the original learning method, now with a complete implementation.
        return hash_password(password)


def add_account(db, name, email, password, role, gym_id=None, phone=""):
    email = str(email).lower()
    if repository.find_by_email(db, email):
        raise HTTPException(409, "An account with this email already exists.")
    user = User(
        name=name,
        email=email,
        password_hash=hash_password(password),
        role=role,
        gym_id=gym_id,
        phone=phone,
    )
    db.add(user)
    # Flush gets the new ID without committing half of an account/profile pair.
    from sqlalchemy.exc import IntegrityError

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists.") from None
    return user


def register_owner(db, form):
    user = add_account(db, form.name, form.email, form.password, "owner")
    save_changes(db)
    return {
        "access_token": create_token(user),
        "token_type": "bearer",
        "user": account_data(db, user),
    }


def login(db, form):
    user = repository.find_by_email(db, str(form.email))
    matches = verify_password(form.password, user.password_hash if user else DUMMY_HASH)
    if user is None or not matches or not user.is_active:
        raise HTTPException(401, "Email or password is incorrect.")
    return {
        "access_token": create_token(user),
        "token_type": "bearer",
        "user": account_data(db, user),
    }
