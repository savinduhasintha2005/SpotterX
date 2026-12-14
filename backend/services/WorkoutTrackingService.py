"""Check off actual sets and complete a workout only when all sets exist."""

from fastapi import HTTPException
from sqlalchemy import func
from backend.models import WorkoutSession, CompletedSet, Exercise
from backend.services.WorkoutPlanService import get_workout, workout_data
from backend.repositories.common import save_changes
from backend.time import today, now
from backend.repositories.WorkoutTrackingRepository import find_session


def get_session(db, actor, workout):
    if workout.scheduled_date != today():
        raise HTTPException(409, "You can log a workout only on its scheduled day.")
    session = find_session(db, workout.id)
    if session is None:
        session = WorkoutSession(
            workout_plan_id=workout.id, member_id=actor.id, session_date=today()
        )
        db.add(session)
        db.flush()
    return session


def record_set(db, actor, workout_id, form):
    # Set creation, editing and completion share the same lock.
    workout = get_workout(db, actor, workout_id, lock=True)
    exercise = (
        db.query(Exercise)
        .filter(Exercise.id == form.exercise_id, Exercise.workout_plan_id == workout.id)
        .first()
    )
    if exercise is None or form.set_number > exercise.sets:
        raise HTTPException(422, "Choose a valid exercise and set number.")
    session = get_session(db, actor, workout)
    if session.completed_at:
        raise HTTPException(409, "This workout is already complete.")
    item = (
        db.query(CompletedSet)
        .filter(
            CompletedSet.session_id == session.id,
            CompletedSet.exercise_id == form.exercise_id,
            CompletedSet.set_number == form.set_number,
        )
        .first()
    )
    if item is None:
        item = CompletedSet(session_id=session.id, **form.model_dump())
        db.add(item)
    else:
        item.actual_reps = form.actual_reps
        item.weight_kg = form.weight_kg
    save_changes(db)
    return workout_data(db, workout)


def complete_workout(db, actor, workout_id):
    workout = get_workout(db, actor, workout_id, lock=True)
    session = get_session(db, actor, workout)
    required = (
        db.query(func.sum(Exercise.sets))
        .filter(Exercise.workout_plan_id == workout.id)
        .scalar()
        or 0
    )
    finished = (
        db.query(func.count(CompletedSet.id))
        .filter(CompletedSet.session_id == session.id)
        .scalar()
    )
    if not required or finished != required:
        raise HTTPException(409, "Finish every set before completing your workout.")
    if session.completed_at is None:
        session.completed_at = now()
    save_changes(db)
    return workout_data(db, workout)
