"""Routes for member fitness progress history and metrics."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import accessible_member, gym_user
from backend.models import FitnessProgress, User
from backend.repositories.common import row_dict

router = APIRouter(prefix="/progress", tags=["Fitness progress"])


class FitnessProgressCreate(BaseModel):
    weight_kg: float = Field(..., gt=0)
    height_cm: float = Field(..., gt=0)
    notes: str = Field(default="", max_length=500)


def _calculate_bmi(weight_kg: float | None, height_cm: float | None) -> float | None:
    if weight_kg is None or height_cm is None or height_cm <= 0:
        return None
    height_m = height_cm / 100.0
    if height_m <= 0:
        return None
    return round(weight_kg / (height_m * height_m), 2)


@router.get("/{member_id}")
def history(
    member_id: int,
    user: User = Depends(gym_user),
    db: Session = Depends(get_db),
):
    accessible_member(db, user, member_id)
    entries = (
        db.query(FitnessProgress)
        .filter(FitnessProgress.member_id == member_id)
        .order_by(FitnessProgress.recorded_on.asc(), FitnessProgress.id.asc())
        .all()
    )
    return [
        {
            **row_dict(entry),
            "bmi": _calculate_bmi(
                getattr(entry, "weight_kg", None),
                getattr(entry, "height_cm", None),
            ),
        }
        for entry in entries
    ]


@router.post("/{member_id}", status_code=status.HTTP_201_CREATED)
def create_entry(
    member_id: int,
    payload: FitnessProgressCreate,
    user: User = Depends(gym_user),
    db: Session = Depends(get_db),
):
    accessible_member(db, user, member_id)
    entry = FitnessProgress(
        member_id=member_id,
        weight_kg=payload.weight_kg,
        height_cm=payload.height_cm,
        notes=payload.notes or "",
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return {
        **row_dict(entry),
        "bmi": _calculate_bmi(
            getattr(entry, "weight_kg", None),
            getattr(entry, "height_cm", None),
        ),
    }


@router.delete("/{member_id}/{entry_id}", status_code=status.HTTP_200_OK)
def delete_entry(
    member_id: int,
    entry_id: int,
    user: User = Depends(gym_user),
    db: Session = Depends(get_db),
):
    accessible_member(db, user, member_id)
    entry = (
        db.query(FitnessProgress)
        .filter(
            FitnessProgress.id == entry_id,
            FitnessProgress.member_id == member_id,
        )
        .first()
    )
    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Progress entry not found.",
        )
    db.delete(entry)
    db.commit()
    return {"deleted": True, "id": entry_id}