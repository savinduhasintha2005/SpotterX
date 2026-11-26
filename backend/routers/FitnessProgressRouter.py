from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import accessible_member, gym_user
from backend.models import FitnessProgress, User
from backend.repositories.common import row_dict

router = APIRouter(prefix="/progress", tags=["Fitness progress"])


@router.get("/{member_id}")
def history(member_id: int, user: User = Depends(gym_user), db: Session = Depends(get_db)):
    accessible_member(db, user, member_id)
    entries = (
        db.query(FitnessProgress)
        .filter_by(member_id=member_id)
        .order_by(FitnessProgress.recorded_on)
        .all()
    )
    return [
        {**row_dict(entry), "bmi": round(entry.weight_kg / (entry.height_cm / 100) ** 2, 1)}
        for entry in entries
    ]
