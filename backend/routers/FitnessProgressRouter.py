from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.dependencies import gym_user, member, accessible_member
from backend.models import User, FitnessProgress
from backend.schemas.FitnessProgressSchema import ProgressForm
from backend.services.FitnessProgressService import record_progress, progress_data
from backend.repositories.FitnessProgressRepository import chronological_entries

router = APIRouter(prefix="/progress", tags=["Fitness progress"])


@router.get("/{member_id}")
def history(
    member_id: int, user: User = Depends(gym_user), db: Session = Depends(get_db)
):
    accessible_member(db, user, member_id)
    rows = chronological_entries(db, member_id)
    return [progress_data(item) for item in rows]


@router.post("", status_code=201)
def create(
    form: ProgressForm, user: User = Depends(member), db: Session = Depends(get_db)
):
    return record_progress(db, user, form)


@router.patch("/{entry_id}")
def update(
    entry_id: int,
    form: ProgressForm,
    user: User = Depends(member),
    db: Session = Depends(get_db),
):
    return record_progress(db, user, form, entry_id=entry_id)
