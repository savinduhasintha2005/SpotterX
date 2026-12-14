"""Workouts have at most one session and one record for each set."""

from backend.models import WorkoutSession, CompletedSet


def find_session(db, workout_id):
    return (
        db.query(WorkoutSession)
        .filter(WorkoutSession.workout_plan_id == workout_id)
        .first()
    )


def completed_sets(db, session_id):
    return db.query(CompletedSet).filter(CompletedSet.session_id == session_id).all()
