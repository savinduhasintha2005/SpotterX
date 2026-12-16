from datetime import date
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.dependencies import accessible_member, coach, gym_user
from backend.models import MemberProfile, User, WorkoutPlan, WorkoutSession
from backend.schemas.WorkoutPlanSchema import CopyWorkoutForm, WorkoutForm
from backend.services import WorkoutPlanService as service

router = APIRouter(prefix="/workouts", tags=["Workout plans"])


@router.get("")
def directory(
    member_id: int | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    date_from: date | None = None,
    date_to: date | None = None,
    search: str = Query("", max_length=100),
    status: Literal["all", "upcoming", "completed"] = "all",
    details: bool = True,
    user: User = Depends(gym_user),
    db: Session = Depends(get_db),
):
    query = db.query(WorkoutPlan).filter(WorkoutPlan.gym_id == user.gym_id)
    if user.role == "member":
        query = query.filter(WorkoutPlan.member_id == user.id)
    elif user.role == "coach":
        query = (
            query.join(MemberProfile, MemberProfile.user_id == WorkoutPlan.member_id)
            .join(User, User.id == MemberProfile.user_id)
            .filter(MemberProfile.coach_id == user.id, User.is_active.is_(True))
        )
    if member_id is not None:
        accessible_member(db, user, member_id)
        query = query.filter(WorkoutPlan.member_id == member_id)
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "The end date must be on or after the start date.")
    if date_from:
        query = query.filter(WorkoutPlan.scheduled_date >= date_from)
    if date_to:
        query = query.filter(WorkoutPlan.scheduled_date <= date_to)
    if search:
        member_names = db.query(User.id).filter(User.name.ilike("%" + search + "%"))
        query = query.filter(
            or_(
                WorkoutPlan.title.ilike("%" + search + "%"),
                WorkoutPlan.category.ilike("%" + search + "%"),
                WorkoutPlan.member_id.in_(member_names),
            )
        )
    if status == "upcoming":
        from backend.time import today

        query = query.filter(WorkoutPlan.scheduled_date >= today())
        query = query.filter(
            ~WorkoutPlan.id.in_(
                db.query(WorkoutSession.workout_plan_id).filter(
                    WorkoutSession.completed_at.is_not(None)
                )
            )
        )
    elif status == "completed":
        query = query.filter(
            WorkoutPlan.id.in_(
                db.query(WorkoutSession.workout_plan_id).filter(
                    WorkoutSession.completed_at.is_not(None)
                )
            )
        )
    total = query.count()
    ordering = (
        WorkoutPlan.scheduled_date
        if status == "upcoming" or date_from
        else WorkoutPlan.scheduled_date.desc()
    )
    rows = (
        query.order_by(ordering, WorkoutPlan.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {
        "items": service.workout_data_many(db, rows, details=details),
        "total": total,
    }


@router.post("", status_code=201)
def create(
    form: WorkoutForm, user: User = Depends(coach), db: Session = Depends(get_db)
):
    return service.create_workout(db, user, form)


@router.get("/{workout_id}")
def read(
    workout_id: int, user: User = Depends(gym_user), db: Session = Depends(get_db)
):
    return service.workout_data(db, service.get_workout(db, user, workout_id))


@router.patch("/{workout_id}")
def update(
    workout_id: int,
    form: WorkoutForm,
    user: User = Depends(coach),
    db: Session = Depends(get_db),
):
    return service.update_workout(db, user, workout_id, form)


@router.post("/{workout_id}/copy", status_code=201)
def copy(
    workout_id: int,
    form: CopyWorkoutForm,
    user: User = Depends(coach),
    db: Session = Depends(get_db),
):
    source = service.get_workout(db, user, workout_id)
    if form.draft is not None:
        return service.create_workout(db, user, WorkoutForm(
            member_id=form.member_id,
            scheduled_date=form.scheduled_date,
            **form.draft.model_dump(),
        ))
    original = service.workout_data(db, source)
    exercises = []
    for exercise in original["exercises"]:
        exercises.append(
            {
                key: exercise[key]
                for key in [
                    "name",
                    "demo_key",
                    "sets",
                    "reps",
                    "rest_seconds",
                    "instructions",
                ]
            }
        )
    new_form = WorkoutForm(
        member_id=form.member_id,
        scheduled_date=form.scheduled_date,
        title=original["title"],
        category=original["category"],
        duration_minutes=original["duration_minutes"],
        notes=original["notes"],
        exercises=exercises,
    )
    return service.create_workout(db, user, new_form)


@router.post("/{workout_id}/revisions", status_code=201)
def revise(
    workout_id: int,
    form: WorkoutForm,
    user: User = Depends(coach),
    db: Session = Depends(get_db),
):
    return service.revise_workout(db, user, workout_id, form)
