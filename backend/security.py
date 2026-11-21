"""Password hashing and short-lived signed login tokens."""

import os
import secrets
from datetime import timedelta
import bcrypt
import jwt
from backend.time import now

# For real deployment set a permanent random JWT_SECRET in the environment.
# An unset key intentionally invalidates development sessions on API restart.
JWT_SECRET = os.getenv("JWT_SECRET") or secrets.token_urlsafe(48)
JWT_ALGORITHM = "HS256"
TOKEN_MINUTES = 15


def hash_password(password):
    password_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt()
    hashed_bytes = bcrypt.hashpw(password_bytes, salt)
    return hashed_bytes.decode("utf-8")


def verify_password(password, password_hash):
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def create_token(user):
    expires_at = now() + timedelta(minutes=TOKEN_MINUTES)
    payload = {"sub": str(user.id), "exp": expires_at, "ver": user.token_version}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
