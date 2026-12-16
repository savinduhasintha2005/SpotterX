"""Routes for member fitness progress history and metrics."""

from datetime import date

from fastapi import APIRouter, Depends
from pydantic import Field
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import accessible_member, gym_user, member
from backend.models import User
from backend.repositories.FitnessProgressRepository import chronological_entries
from backend.schemas.FitnessProgressSchema import ProgressForm
from backend.services.FitnessProgressService import delete_progress, progress_data, record_progress
from backend.time import today

router = APIRouter(prefix="/progress", tags=["Fitness progress"])


class BranchProgressForm(ProgressForm):
    recorded_on: date = Field(default_factory=today)


@router.get("/{member_id}")
def history(
    member_id: int, user: User = Depends(gym_user), db: Session = Depends(get_db)
):
    accessible_member(db, user, member_id)
    return [progress_data(entry) for entry in chronological_entries(db, member_id)]


@router.post("/{member_id}", status_code=201)
def create_entry(
    member_id: int,
    form: BranchProgressForm,
    user: User = Depends(gym_user),
    db: Session = Depends(get_db),
):
    return record_progress(db, user, form, member_id=member_id)


@router.patch("/{member_id}/{entry_id}")
def update_entry(
    member_id: int,
    entry_id: int,
    form: ProgressForm,
    user: User = Depends(gym_user),
    db: Session = Depends(get_db),
):
    return record_progress(db, user, form, member_id=member_id, entry_id=entry_id)


@router.delete("/{member_id}/{entry_id}")
def delete_entry(
    member_id: int,
    entry_id: int,
    user: User = Depends(gym_user),
    db: Session = Depends(get_db),
):
    return delete_progress(db, user, member_id, entry_id)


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
