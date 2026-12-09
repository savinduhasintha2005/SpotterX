"""Read a workout and its exercise lineup from the database."""

from backend.models import WorkoutPlan, Exercise


def find_in_gym(db, gym_id, workout_id, lock=False):
    query = db.query(WorkoutPlan).filter(
        WorkoutPlan.id == workout_id, WorkoutPlan.gym_id == gym_id
    )
    if lock:
        query = query.with_for_update().populate_existing()
    return query.first()


def ordered_exercises(db, workout_id):
    return (
        db.query(Exercise)
        .filter(Exercise.workout_plan_id == workout_id)
        .order_by(Exercise.position)
        .all()
    )


def add_exercises(db, workout_id, exercise_forms):
    for index, form in enumerate(exercise_forms):
        exercise = Exercise(
            workout_plan_id=workout_id, position=index + 1, **form.model_dump()
        )
        db.add(exercise)
