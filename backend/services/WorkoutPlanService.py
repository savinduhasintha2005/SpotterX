"""Build, assign and copy workout plans for the coach's own members."""

from fastapi import HTTPException
from backend.dependencies import accessible_member
from backend.models import WorkoutPlan, Exercise, WorkoutSession, CompletedSet, User
from backend.repositories.common import row_dict, save_changes
from backend.services.NotificationService import notify
from backend.repositories import WorkoutPlanRepository as repository
from backend.repositories.WorkoutTrackingRepository import find_session, completed_sets


def get_workout(db, actor, workout_id, lock=False):
    workout = repository.find_in_gym(db, actor.gym_id, workout_id, lock=lock)
    if workout is None:
        raise HTTPException(404, "Workout not found.")
    accessible_member(db, actor, workout.member_id)
    return workout


def workout_data_many(db, workouts, details=True):
    """Fetch child rows once per page, then group them by their parent ID."""
    if not workouts:
        return []
    workout_ids = [workout.id for workout in workouts]
    account_ids = {workout.member_id for workout in workouts}
    account_ids.update(workout.coach_id for workout in workouts)
    names = dict(db.query(User.id, User.name).filter(User.id.in_(account_ids)).all())
    if not details:
        from sqlalchemy import func

        counts = {
            row[0]: (row[1], row[2])
            for row in db.query(
                Exercise.workout_plan_id,
                func.count(Exercise.id),
                func.sum(Exercise.sets),
            )
            .filter(Exercise.workout_plan_id.in_(workout_ids))
            .group_by(Exercise.workout_plan_id)
        }
        sessions = {
            row[0]: (row[1], row[2])
            for row in db.query(
                WorkoutSession.workout_plan_id,
                WorkoutSession.completed_at,
                func.count(CompletedSet.id),
            )
            .outerjoin(CompletedSet, CompletedSet.session_id == WorkoutSession.id)
            .filter(WorkoutSession.workout_plan_id.in_(workout_ids))
            .group_by(
                WorkoutSession.id,
                WorkoutSession.workout_plan_id,
                WorkoutSession.completed_at,
            )
        }
        results = []
        for workout in workouts:
            exercise_count, total_sets = counts.get(workout.id, (0, 0))
            completed_at, finished = sessions.get(workout.id, (None, 0))
            results.append(
                {
                    **row_dict(workout),
                    "member_name": names[workout.member_id],
                    "coach_name": names[workout.coach_id],
                    "exercises": [],
                    "completed_sets": [],
                    "exercise_count": exercise_count,
                    "total_sets": total_sets,
                    "started": workout.id in sessions,
                    "completed": completed_at is not None,
                    "completion_percent": (
                        round(finished / total_sets * 100) if total_sets else 0
                    ),
                }
            )
        return results
    exercises_by_workout = {workout.id: [] for workout in workouts}
    for exercise in (
        db.query(Exercise)
        .filter(Exercise.workout_plan_id.in_(workout_ids))
        .order_by(Exercise.workout_plan_id, Exercise.position, Exercise.id)
    ):
        exercises_by_workout[exercise.workout_plan_id].append(exercise)
    sessions = (
        db.query(WorkoutSession)
        .filter(WorkoutSession.workout_plan_id.in_(workout_ids))
        .order_by(WorkoutSession.id)
        .all()
    )
    session_by_workout = {}
    sets_by_session = {session.id: [] for session in sessions}
    for session in sessions:
        session_by_workout.setdefault(session.workout_plan_id, session)
    if sessions:
        for entry in (
            db.query(CompletedSet)
            .filter(CompletedSet.session_id.in_(sets_by_session))
            .order_by(CompletedSet.id)
        ):
            sets_by_session[entry.session_id].append(row_dict(entry))
    results = []
    for workout in workouts:
        exercises = exercises_by_workout[workout.id]
        session = session_by_workout.get(workout.id)
        saved_sets = sets_by_session[session.id] if session else []
        total_sets = sum(exercise.sets for exercise in exercises)
        result = row_dict(workout)
        result.update(
            {
                "member_name": names[workout.member_id],
                "coach_name": names[workout.coach_id],
                "exercises": [row_dict(exercise) for exercise in exercises],
                "exercise_count": len(exercises),
                "started": session is not None,
                "completed_sets": saved_sets,
                "completed": session is not None and session.completed_at is not None,
                "total_sets": total_sets,
                "completion_percent": (
                    round(len(saved_sets) / total_sets * 100) if total_sets else 0
                ),
            }
        )
        results.append(result)
    return results


def workout_data(db, workout):
    return workout_data_many(db, [workout])[0]


def create_workout(db, actor, form, revised_from_id=None):
    account, profile = accessible_member(db, actor, form.member_id)
    workout = WorkoutPlan(
        gym_id=actor.gym_id,
        coach_id=actor.id,
        revised_from_id=revised_from_id,
        **form.model_dump(exclude={"exercises"})
    )
    db.add(workout)
    db.flush()
    repository.add_exercises(db, workout.id, form.exercises)
    notify(
        db,
        account.id,
        (
            "Your workout plan has been revised"
            if revised_from_id
            else "A new workout is ready"
        ),
        form.title + " has been added to your schedule.",
        "workout",
    )
    save_changes(db)
    return workout_data(db, workout)


def update_workout(db, actor, workout_id, form):
    workout = get_workout(db, actor, workout_id, lock=True)
    accessible_member(db, actor, form.member_id)
    if workout.member_id != form.member_id and (
        workout.revised_from_id
        or db.query(WorkoutPlan.id)
        .filter(WorkoutPlan.revised_from_id == workout.id)
        .first()
    ):
        raise HTTPException(
            422, "Workouts with revision history must stay assigned to the same member."
        )
    # Once a session starts, keep its original exercises and recorded history.
    if find_session(db, workout.id):
        raise HTTPException(
            409, "This workout has started. Copy it to create a revised plan."
        )
    for key, value in form.model_dump(exclude={"exercises"}).items():
        setattr(workout, key, value)
    db.query(Exercise).filter(Exercise.workout_plan_id == workout.id).delete()
    repository.add_exercises(db, workout.id, form.exercises)
    notify(
        db,
        form.member_id,
        "Your workout plan has been updated",
        form.title + " has been updated by your coach.",
        "workout",
    )
    save_changes(db)
    return workout_data(db, workout)


def revise_workout(db, actor, workout_id, form):
    original = get_workout(db, actor, workout_id, lock=True)
    if original.member_id != form.member_id:
        raise HTTPException(
            422,
            "A revision must stay assigned to the same member. Use copy for another member.",
        )
    from backend.time import today

    if form.scheduled_date < today():
        raise HTTPException(
            422, "Schedule the revised workout for today or a future date."
        )
    return create_workout(db, actor, form, revised_from_id=original.id)
