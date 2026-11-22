# Backend/repositories/common.py (Credential Stripping Helper)
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError


def row_dict(row):
    """Convert SQLAlchemy model instance to dict while omitting sensitive credentials."""
    if row is None:
        return None
    result = {}
    for column in row.__table__.columns:
        # Strictly omit password hash and token version from API responses
        if column.name not in ("password_hash", "token_version"):
            result[column.name] = getattr(row, column.name)
    return result


def save_changes(db):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409, "This record already exists or conflicts with another record."
        ) from None
