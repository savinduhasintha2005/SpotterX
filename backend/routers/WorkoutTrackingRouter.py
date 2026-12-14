from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.dependencies import member
from backend.models import User
from backend.schemas.WorkoutTrackingSchema import SetForm
from backend.services import WorkoutTrackingService as service

router = APIRouter(prefix="/workout-tracking", tags=["Workout tracking"])


@router.put("/{workout_id}/sets")
def record_set(
    workout_id: int,
    form: SetForm,
    user: User = Depends(member),
    db: Session = Depends(get_db),
):
    return service.record_set(db, user, workout_id, form)


@router.post("/{workout_id}/complete")
def complete(
    workout_id: int, user: User = Depends(member), db: Session = Depends(get_db)
):
    return service.complete_workout(db, user, workout_id)
