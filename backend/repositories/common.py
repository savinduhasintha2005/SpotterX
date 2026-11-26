from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError


def row_dict(row):
    if row is None:
        return None
    result = {}
    for column in row.__table__.columns:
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
