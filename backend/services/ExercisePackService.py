"""Starter exercise packs and gym-scoped custom pack CRUD."""

from copy import deepcopy
from fastapi import HTTPException

from backend.models import ExercisePack
from backend.repositories.common import row_dict, save_changes
from backend.time import now

STARTER_PACKS = [
    {
        "id": "starter-full-body",
        "title": "Full Body Foundations",
        "category": "Full body",
        "duration_minutes": 45,
        "exercises": [
            {
                "name": "Goblet Squat",
                "demo_key": "exercise-0043",
                "sets": 3,
                "reps": "10-12",
                "rest_seconds": 60,
                "instructions": "Keep chest tall and sit back between your knees.",
            },
            {
                "name": "Push-Up",
                "demo_key": "exercise-0012",
                "sets": 3,
                "reps": "8-12",
                "rest_seconds": 60,
                "instructions": "Maintain a rigid plank line from head to heels.",
            },
            {
                "name": "Dumbbell Row",
                "demo_key": "exercise-0021",
                "sets": 3,
                "reps": "10",
                "rest_seconds": 60,
                "instructions": "Pull elbow toward your hip without twisting torso.",
            },
        ],
    },
    {
        "id": "starter-upper-strength",
        "title": "Upper Body Strength",
        "category": "Upper body",
        "duration_minutes": 50,
        "exercises": [
            {
                "name": "Bench Press",
                "demo_key": "exercise-0001",
                "sets": 4,
                "reps": "6-8",
                "rest_seconds": 90,
                "instructions": "Lower bar to mid-chest with controlled tempo.",
            },
            {
                "name": "Lat Pulldown",
                "demo_key": "exercise-0024",
                "sets": 3,
                "reps": "10-12",
                "rest_seconds": 75,
                "instructions": "Drive elbows down toward your sides.",
            },
            {
                "name": "Overhead Press",
                "demo_key": "exercise-0031",
                "sets": 3,
                "reps": "8-10",
                "rest_seconds": 75,
                "instructions": "Brace core and press straight overhead.",
            },
        ],
    },
    {
        "id": "starter-lower-legs",
        "title": "Lower Body Power",
        "category": "Legs",
        "duration_minutes": 55,
        "exercises": [
            {
                "name": "Barbell Back Squat",
                "demo_key": "exercise-0041",
                "sets": 4,
                "reps": "6-8",
                "rest_seconds": 120,
                "instructions": "Drive knees out and hit parallel depth.",
            },
            {
                "name": "Romanian Deadlift",
                "demo_key": "exercise-0048",
                "sets": 3,
                "reps": "8-10",
                "rest_seconds": 90,
                "instructions": "Hinge at hips while keeping bar close to shins.",
            },
            {
                "name": "Walking Lunge",
                "demo_key": "exercise-0052",
                "sets": 3,
                "reps": "12 each",
                "rest_seconds": 60,
                "instructions": "Step smoothly and push through front heel.",
            },
        ],
    },
    {
        "id": "starter-push-hypertrophy",
        "title": "Push Hypertrophy",
        "category": "Push",
        "duration_minutes": 50,
        "exercises": [
            {
                "name": "Incline Dumbbell Press",
                "demo_key": "exercise-0005",
                "sets": 4,
                "reps": "8-12",
                "rest_seconds": 75,
                "instructions": "Control the stretch at the bottom of each rep.",
            },
            {
                "name": "Lateral Raise",
                "demo_key": "exercise-0035",
                "sets": 3,
                "reps": "12-15",
                "rest_seconds": 45,
                "instructions": "Lift with elbows slightly bent to shoulder height.",
            },
        ],
    },
    {
        "id": "starter-pull-back",
        "title": "Pull & Posture Builder",
        "category": "Pull",
        "duration_minutes": 45,
        "exercises": [
            {
                "name": "Seated Cable Row",
                "demo_key": "exercise-0026",
                "sets": 3,
                "reps": "10-12",
                "rest_seconds": 60,
                "instructions": "Squeeze shoulder blades together at peak contraction.",
            },
            {
                "name": "Face Pull",
                "demo_key": "exercise-0038",
                "sets": 3,
                "reps": "12-15",
                "rest_seconds": 45,
                "instructions": "Pull rope toward forehead with thumbs back.",
            },
        ],
    },
    {
        "id": "starter-core-stability",
        "title": "Core & Stability",
        "category": "Core",
        "duration_minutes": 30,
        "exercises": [
            {
                "name": "Forearm Plank",
                "demo_key": "exercise-0061",
                "sets": 3,
                "reps": "45s",
                "rest_seconds": 45,
                "instructions": "Keep glutes and abs engaged without sagging.",
            },
            {
                "name": "Dead Bug",
                "demo_key": "exercise-0064",
                "sets": 3,
                "reps": "10 each",
                "rest_seconds": 45,
                "instructions": "Press lower back flat into the floor.",
            },
        ],
    },
    {
        "id": "starter-cardio-conditioning",
        "title": "Metabolic Conditioning",
        "category": "Cardio",
        "duration_minutes": 35,
        "exercises": [
            {
                "name": "Kettlebell Swing",
                "demo_key": "exercise-0070",
                "sets": 4,
                "reps": "15",
                "rest_seconds": 60,
                "instructions": "Snap hips forward forcefully; arms stay relaxed.",
            },
            {
                "name": "Mountain Climbers",
                "demo_key": "exercise-0074",
                "sets": 3,
                "reps": "30s",
                "rest_seconds": 45,
                "instructions": "Keep shoulders stacked over wrists.",
            },
        ],
    },
    {
        "id": "starter-mobility-recovery",
        "title": "Mobility & Recovery Flow",
        "category": "Mobility",
        "duration_minutes": 25,
        "exercises": [
            {
                "name": "World's Greatest Stretch",
                "demo_key": "exercise-0081",
                "sets": 2,
                "reps": "6 each",
                "rest_seconds": 30,
                "instructions": "Rotate thoracic spine toward the ceiling slowly.",
            },
            {
                "name": "Cat-Cow",
                "demo_key": "exercise-0084",
                "sets": 2,
                "reps": "10",
                "rest_seconds": 30,
                "instructions": "Move through full spinal flexion and extension.",
            },
        ],
    },
]


def starter_data():
    return [
        {
            **deepcopy(pack),
            "is_starter": True,
            "notes": "Adapt exercises, sets, reps and rest to the member's goals and current ability.",
        }
        for pack in STARTER_PACKS
    ]


def pack_data(pack):
    return {**row_dict(pack), "is_starter": False}


def get_pack(db, actor, pack_id, lock=False):
    query = db.query(ExercisePack).filter(
        ExercisePack.gym_id == actor.gym_id,
        ExercisePack.id == pack_id,
    )
    if lock:
        query = query.with_for_update().populate_existing()
    pack = query.first()
    if pack is None:
        raise HTTPException(404, "Exercise pack not found.")
    return pack


def read_pack(db, actor, pack_id):
    if pack_id.startswith("starter-"):
        pack = next((item for item in starter_data() if item["id"] == pack_id), None)
        if pack is None:
            raise HTTPException(404, "Exercise pack not found.")
        return pack
    try:
        key = int(pack_id)
    except ValueError:
        raise HTTPException(404, "Exercise pack not found.") from None
    return pack_data(get_pack(db, actor, key))


def save_pack(db, actor, form, pack_id=None):
    values = form.model_dump()
    if pack_id is None:
        pack = ExercisePack(gym_id=actor.gym_id, created_by=actor.id, **values)
        db.add(pack)
    else:
        pack = get_pack(db, actor, pack_id, lock=True)
        for key, value in values.items():
            setattr(pack, key, value)
        pack.updated_at = now()
    save_changes(db)
    return pack_data(pack)
