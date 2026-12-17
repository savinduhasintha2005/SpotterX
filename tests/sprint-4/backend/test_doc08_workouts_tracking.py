"""Backend QA Doc 08 — Workout Plans, Revisions & Set Tracking (SPOT-340).

Covers all endpoints in:
  - backend/routers/WorkoutPlanRouter.py     (/api/v1/workouts*)
  - backend/routers/WorkoutTrackingRouter.py (/api/v1/workout-tracking*)
"""

from datetime import timedelta
import os
import tempfile

os.environ.setdefault("SPOTTERX_ENV_FILE", "")
os.environ["APP_ENV"] = "testing"

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from backend.bootstrap import ensure_plans
from backend.database import Base, get_db
from backend.main import app
from backend.models import (
    CoachProfile,
    CompletedSet,
    Gym,
    GymApplication,
    GymSubscription,
    MemberProfile,
    MembershipPlan,
    Notification,
    PlatformPlan,
    User,
)
from backend.security import create_token, hash_password
from backend.time import today


@pytest.fixture()
def workout_env():
    """Isolated dual-gym SQLite DB for Workouts & Set Tracking QA."""
    tmpdir = tempfile.TemporaryDirectory()
    db_path = os.path.join(tmpdir.name, "doc08_workouts.sqlite")
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _fk(conn, _record):
        conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    pw_hash = hash_password("WorkoutPass123")
    cur = today()

    with SessionLocal() as db:
        ensure_plans(db)
        free_plan = db.query(PlatformPlan).filter_by(slug="free").one()

        gym_a = Gym(name="Alpha Gym", address="Colombo", currency="LKR")
        gym_b = Gym(name="Beta Gym", address="Galle", currency="LKR")
        db.add_all([gym_a, gym_b])
        db.flush()

        owner_a = User(name="Owner A", email="owner_a@doc08.com", role="owner", gym_id=gym_a.id, password_hash=pw_hash)
        coach_a1 = User(name="Coach A1", email="coach_a1@doc08.com", role="coach", gym_id=gym_a.id, password_hash=pw_hash)
        coach_a2 = User(name="Coach A2", email="coach_a2@doc08.com", role="coach", gym_id=gym_a.id, password_hash=pw_hash)
        member_a1 = User(name="Member A1", email="member_a1@doc08.com", role="member", gym_id=gym_a.id, password_hash=pw_hash)
        member_a2 = User(name="Member A2", email="member_a2@doc08.com", role="member", gym_id=gym_a.id, password_hash=pw_hash)

        owner_b = User(name="Owner B", email="owner_b@doc08.com", role="owner", gym_id=gym_b.id, password_hash=pw_hash)
        coach_b1 = User(name="Coach B1", email="coach_b1@doc08.com", role="coach", gym_id=gym_b.id, password_hash=pw_hash)
        member_b1 = User(name="Member B1", email="member_b1@doc08.com", role="member", gym_id=gym_b.id, password_hash=pw_hash)

        db.add_all([owner_a, coach_a1, coach_a2, member_a1, member_a2, owner_b, coach_b1, member_b1])
        db.flush()

        db.add_all([
            GymApplication(gym_id=gym_a.id, owner_id=owner_a.id, requested_plan_id=free_plan.id, legal_name="Alpha", business_email=owner_a.email, city="Colombo", status="verified"),
            GymSubscription(gym_id=gym_a.id, plan_id=free_plan.id, member_limit=20, coach_limit=5, status="active"),
            GymApplication(gym_id=gym_b.id, owner_id=owner_b.id, requested_plan_id=free_plan.id, legal_name="Beta", business_email=owner_b.email, city="Galle", status="verified"),
            GymSubscription(gym_id=gym_b.id, plan_id=free_plan.id, member_limit=20, coach_limit=5, status="active"),
        ])

        plan_a = MembershipPlan(gym_id=gym_a.id, name="Standard", price=5000, duration_days=30, is_active=True)
        plan_b = MembershipPlan(gym_id=gym_b.id, name="Beta Plan", price=6000, duration_days=30, is_active=True)
        db.add_all([plan_a, plan_b])
        db.flush()

        db.add_all([
            CoachProfile(user_id=coach_a1.id, specialty="Strength", bio="A1"),
            CoachProfile(user_id=coach_a2.id, specialty="Cardio", bio="A2"),
            CoachProfile(user_id=coach_b1.id, specialty="Mobility", bio="B1"),
            MemberProfile(
                user_id=member_a1.id, coach_id=coach_a1.id, membership_plan_id=plan_a.id,
                age=25, height_cm=175.0, weight_kg=74.0, target_weight_kg=72.0,
                fitness_goal="Strength", renewal_date=cur + timedelta(days=30),
            ),
            MemberProfile(
                user_id=member_a2.id, coach_id=coach_a2.id, membership_plan_id=plan_a.id,
                age=28, height_cm=180.0, weight_kg=80.0, target_weight_kg=76.0,
                fitness_goal="Lean", renewal_date=cur + timedelta(days=30),
            ),
            MemberProfile(
                user_id=member_b1.id, coach_id=coach_b1.id, membership_plan_id=plan_b.id,
                age=26, height_cm=168.0, weight_kg=64.0, target_weight_kg=62.0,
                fitness_goal="Endurance", renewal_date=cur + timedelta(days=30),
            ),
        ])
        db.commit()

        headers = {
            "owner_a": {"Authorization": "Bearer " + create_token(owner_a)},
            "coach_a1": {"Authorization": "Bearer " + create_token(coach_a1)},
            "coach_a2": {"Authorization": "Bearer " + create_token(coach_a2)},
            "member_a1": {"Authorization": "Bearer " + create_token(member_a1)},
            "member_a2": {"Authorization": "Bearer " + create_token(member_a2)},
            "coach_b1": {"Authorization": "Bearer " + create_token(coach_b1)},
            "member_b1": {"Authorization": "Bearer " + create_token(member_b1)},
        }
        ids = {
            "gym_a": gym_a.id,
            "coach_a1": coach_a1.id,
            "member_a1": member_a1.id,
            "member_a2": member_a2.id,
            "member_b1": member_b1.id,
        }

    def override_db():
        with SessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as client:
            yield client, SessionLocal, ids, headers
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
        tmpdir.cleanup()


def _workout_payload(member_id: int, scheduled_date=None, title="Upper Push Day", sets=2):
    return {
        "member_id": member_id,
        "scheduled_date": (scheduled_date or today()).isoformat(),
        "title": title,
        "category": "Push",
        "duration_minutes": 45,
        "notes": "Focus on form",
        "exercises": [
            {"name": "Bench Press", "demo_key": "exercise-0001", "sets": sets, "reps": "8-10", "rest_seconds": 90, "instructions": "Full ROM"},
        ],
    }


def test_tc_be08_01_coach_create_workout_and_rbac(workout_env):
    client, SessionLocal, ids, headers = workout_env

    for role in ("owner_a", "member_a1"):
        assert client.post("/api/v1/workouts", headers=headers[role], json=_workout_payload(ids["member_a1"])).status_code == 403

    res = client.post("/api/v1/workouts", headers=headers["coach_a1"], json=_workout_payload(ids["member_a1"]))
    assert res.status_code == 201
    w = res.json()
    assert w["member_name"] == "Member A1"
    assert w["coach_name"] == "Coach A1"
    assert w["exercise_count"] == 1
    assert w["total_sets"] == 2
    assert w["completed"] is False

    with SessionLocal() as db:
        notif = db.query(Notification).filter_by(user_id=ids["member_a1"], title="A new workout is ready").first()
        assert notif is not None


def test_tc_be08_02_create_workout_blocks_unassigned_or_foreign_member(workout_env):
    client, _sl, ids, headers = workout_env

    assert client.post("/api/v1/workouts", headers=headers["coach_a1"], json=_workout_payload(ids["member_a2"])).status_code == 404
    assert client.post("/api/v1/workouts", headers=headers["coach_a1"], json=_workout_payload(ids["member_b1"])).status_code == 404


def test_tc_be08_03_workout_directory_scoping_and_filters(workout_env):
    client, _sl, ids, headers = workout_env
    cur = today()
    tomorrow = cur + timedelta(days=1)

    client.post("/api/v1/workouts", headers=headers["coach_a1"], json=_workout_payload(ids["member_a1"], cur, "Alpha Push"))
    client.post("/api/v1/workouts", headers=headers["coach_a2"], json=_workout_payload(ids["member_a2"], tomorrow, "Beta Pull"))
    client.post("/api/v1/workouts", headers=headers["coach_b1"], json=_workout_payload(ids["member_b1"], cur, "Foreign Legs"))

    owner_list = client.get("/api/v1/workouts", headers=headers["owner_a"]).json()
    assert owner_list["total"] == 2
    assert {w["member_id"] for w in owner_list["items"]} == {ids["member_a1"], ids["member_a2"]}

    coach_list = client.get("/api/v1/workouts", headers=headers["coach_a1"]).json()
    assert coach_list["total"] == 1 and coach_list["items"][0]["member_id"] == ids["member_a1"]

    member_list = client.get("/api/v1/workouts?status=upcoming&search=Alpha", headers=headers["member_a1"]).json()
    assert member_list["total"] == 1 and member_list["items"][0]["title"] == "Alpha Push"

    assert client.get(f"/api/v1/workouts?member_id={ids['member_b1']}", headers=headers["owner_a"]).status_code == 404
    bad_dates = client.get(f"/api/v1/workouts?date_from={tomorrow.isoformat()}&date_to={cur.isoformat()}", headers=headers["owner_a"])
    assert bad_dates.status_code == 422


def test_tc_be08_04_workout_directory_summary_details_false(workout_env):
    client, _sl, ids, headers = workout_env

    client.post("/api/v1/workouts", headers=headers["coach_a1"], json=_workout_payload(ids["member_a1"], sets=3))
    summary = client.get("/api/v1/workouts?details=false", headers=headers["member_a1"]).json()["items"][0]
    assert summary["exercises"] == []
    assert summary["completed_sets"] == []
    assert summary["exercise_count"] == 1
    assert summary["total_sets"] == 3
    assert summary["started"] is False
    assert summary["completion_percent"] == 0


def test_tc_be08_05_read_single_workout_isolation(workout_env):
    client, _sl, ids, headers = workout_env

    wid = client.post("/api/v1/workouts", headers=headers["coach_a1"], json=_workout_payload(ids["member_a1"])).json()["id"]
    for allowed in ("owner_a", "coach_a1", "member_a1"):
        assert client.get(f"/api/v1/workouts/{wid}", headers=headers[allowed]).status_code == 200
    for denied in ("coach_a2", "member_a2", "member_b1"):
        assert client.get(f"/api/v1/workouts/{wid}", headers=headers[denied]).status_code == 404


def test_tc_be08_06_coach_update_unstarted_workout(workout_env):
    client, SessionLocal, ids, headers = workout_env

    wid = client.post("/api/v1/workouts", headers=headers["coach_a1"], json=_workout_payload(ids["member_a1"])).json()["id"]
    edit_payload = _workout_payload(ids["member_a1"], title="Updated Push", sets=3)

    assert client.patch(f"/api/v1/workouts/{wid}", headers=headers["owner_a"], json=edit_payload).status_code == 403
    assert client.patch(f"/api/v1/workouts/{wid}", headers=headers["member_a1"], json=edit_payload).status_code == 403

    updated = client.patch(f"/api/v1/workouts/{wid}", headers=headers["coach_a1"], json=edit_payload)
    assert updated.status_code == 200
    assert updated.json()["title"] == "Updated Push"
    assert updated.json()["total_sets"] == 3

    with SessionLocal() as db:
        assert db.query(Notification).filter_by(user_id=ids["member_a1"], title="Your workout plan has been updated").first() is not None


def test_tc_be08_07_patch_locked_after_session_started(workout_env):
    client, _sl, ids, headers = workout_env

    w = client.post("/api/v1/workouts", headers=headers["coach_a1"], json=_workout_payload(ids["member_a1"])).json()
    ex_id = w["exercises"][0]["id"]
    assert client.put(
        f"/api/v1/workout-tracking/{w['id']}/sets",
        headers=headers["member_a1"],
        json={"exercise_id": ex_id, "set_number": 1, "actual_reps": 10, "weight_kg": 40},
    ).status_code == 200

    locked = client.patch(
        f"/api/v1/workouts/{w['id']}",
        headers=headers["coach_a1"],
        json=_workout_payload(ids["member_a1"], title="Should Fail"),
    )
    assert locked.status_code == 409
    assert "started" in locked.json()["detail"].lower()


def test_tc_be08_08_copy_workout_and_draft_override(workout_env):
    client, _sl, ids, headers = workout_env
    future = today() + timedelta(days=2)

    w = client.post("/api/v1/workouts", headers=headers["coach_a1"], json=_workout_payload(ids["member_a1"], title="Template A")).json()
    copied = client.post(
        f"/api/v1/workouts/{w['id']}/copy",
        headers=headers["coach_a1"],
        json={"member_id": ids["member_a1"], "scheduled_date": future.isoformat()},
    )
    assert copied.status_code == 201
    cb = copied.json()
    assert cb["id"] != w["id"]
    assert cb["title"] == "Template A"
    assert cb["revised_from_id"] is None

    draft_copy = client.post(
        f"/api/v1/workouts/{w['id']}/copy",
        headers=headers["coach_a1"],
        json={
            "member_id": ids["member_a1"],
            "scheduled_date": (future + timedelta(days=1)).isoformat(),
            "draft": {
                "title": "Draft Override",
                "category": "Full body",
                "duration_minutes": 30,
                "notes": "Custom draft",
                "exercises": [{"name": "Push-Up", "demo_key": "", "sets": 2, "reps": "15", "rest_seconds": 45, "instructions": ""}],
            },
        },
    )
    assert draft_copy.status_code == 201 and draft_copy.json()["title"] == "Draft Override"


def test_tc_be08_09_revise_workout_lineage_and_member_guards(workout_env):
    client, SessionLocal, ids, headers = workout_env
    cur = today()
    # Add second member to coach_a1 so cross-member revision 422 check applies within coach's roster
    with SessionLocal() as db:
        m3 = User(name="Member A3", email="m3@doc08.com", role="member", gym_id=ids["gym_a"], password_hash=hash_password("WorkoutPass123"))
        db.add(m3)
        db.flush()
        plan_a = db.query(MembershipPlan).filter_by(gym_id=ids["gym_a"]).first()
        db.add(MemberProfile(
            user_id=m3.id, coach_id=ids["coach_a1"], membership_plan_id=plan_a.id,
            age=23, height_cm=172.0, weight_kg=68.0, target_weight_kg=66.0,
            fitness_goal="Fitness", renewal_date=cur + timedelta(days=30),
        ))
        db.commit()
        m3_id = m3.id

    orig = client.post("/api/v1/workouts", headers=headers["coach_a1"], json=_workout_payload(ids["member_a1"], title="Base Plan")).json()

    past_rev = client.post(
        f"/api/v1/workouts/{orig['id']}/revisions",
        headers=headers["coach_a1"],
        json=_workout_payload(ids["member_a1"], cur - timedelta(days=1), "Past Revision"),
    )
    assert past_rev.status_code == 422

    cross_member_rev = client.post(
        f"/api/v1/workouts/{orig['id']}/revisions",
        headers=headers["coach_a1"],
        json=_workout_payload(m3_id, cur, "Other Member Revision"),
    )
    assert cross_member_rev.status_code == 422

    rev = client.post(
        f"/api/v1/workouts/{orig['id']}/revisions",
        headers=headers["coach_a1"],
        json=_workout_payload(ids["member_a1"], cur + timedelta(days=1), "Revised Plan"),
    )
    assert rev.status_code == 201
    assert rev.json()["revised_from_id"] == orig["id"]

    reassign_orig = client.patch(
        f"/api/v1/workouts/{orig['id']}",
        headers=headers["coach_a1"],
        json=_workout_payload(m3_id, cur, "Reassign"),
    )
    assert reassign_orig.status_code == 422


def test_tc_be08_10_member_record_and_upsert_sets(workout_env):
    client, SessionLocal, ids, headers = workout_env

    w = client.post("/api/v1/workouts", headers=headers["coach_a1"], json=_workout_payload(ids["member_a1"], sets=2)).json()
    ex_id = w["exercises"][0]["id"]

    for role in ("owner_a", "coach_a1"):
        assert client.put(
            f"/api/v1/workout-tracking/{w['id']}/sets",
            headers=headers[role],
            json={"exercise_id": ex_id, "set_number": 1, "actual_reps": 10, "weight_kg": 40},
        ).status_code == 403

    r1 = client.put(
        f"/api/v1/workout-tracking/{w['id']}/sets",
        headers=headers["member_a1"],
        json={"exercise_id": ex_id, "set_number": 1, "actual_reps": 10, "weight_kg": 40},
    )
    assert r1.status_code == 200
    assert r1.json()["started"] is True
    assert r1.json()["completion_percent"] == 50

    r1_edit = client.put(
        f"/api/v1/workout-tracking/{w['id']}/sets",
        headers=headers["member_a1"],
        json={"exercise_id": ex_id, "set_number": 1, "actual_reps": 12, "weight_kg": 45},
    )
    assert r1_edit.status_code == 200
    assert len(r1_edit.json()["completed_sets"]) == 1
    assert r1_edit.json()["completed_sets"][0]["actual_reps"] == 12

    with SessionLocal() as db:
        assert db.query(CompletedSet).count() == 1


def test_tc_be08_11_tracking_guards_schedule_day_exercise_and_owner(workout_env):
    client, _sl, ids, headers = workout_env
    future = today() + timedelta(days=1)

    w_today = client.post("/api/v1/workouts", headers=headers["coach_a1"], json=_workout_payload(ids["member_a1"], sets=2)).json()
    w_future = client.post("/api/v1/workouts", headers=headers["coach_a1"], json=_workout_payload(ids["member_a1"], future, "Tomorrow", sets=2)).json()

    assert client.put(
        f"/api/v1/workout-tracking/{w_future['id']}/sets",
        headers=headers["member_a1"],
        json={"exercise_id": w_future["exercises"][0]["id"], "set_number": 1, "actual_reps": 8, "weight_kg": 20},
    ).status_code == 409

    assert client.put(
        f"/api/v1/workout-tracking/{w_today['id']}/sets",
        headers=headers["member_a1"],
        json={"exercise_id": w_today["exercises"][0]["id"], "set_number": 3, "actual_reps": 8, "weight_kg": 20},
    ).status_code == 422

    assert client.put(
        f"/api/v1/workout-tracking/{w_today['id']}/sets",
        headers=headers["member_a2"],
        json={"exercise_id": w_today["exercises"][0]["id"], "set_number": 1, "actual_reps": 8, "weight_kg": 20},
    ).status_code == 404


def test_tc_be08_12_complete_blocked_when_sets_incomplete(workout_env):
    client, _sl, ids, headers = workout_env

    w = client.post("/api/v1/workouts", headers=headers["coach_a1"], json=_workout_payload(ids["member_a1"], sets=2)).json()
    ex_id = w["exercises"][0]["id"]
    client.put(
        f"/api/v1/workout-tracking/{w['id']}/sets",
        headers=headers["member_a1"],
        json={"exercise_id": ex_id, "set_number": 1, "actual_reps": 10, "weight_kg": 40},
    )

    premature = client.post(f"/api/v1/workout-tracking/{w['id']}/complete", headers=headers["member_a1"])
    assert premature.status_code == 409
    assert "finish every set" in premature.json()["detail"].lower()


def test_tc_be08_13_complete_workout_idempotent_and_locks_further_edits(workout_env):
    client, _sl, ids, headers = workout_env

    w = client.post("/api/v1/workouts", headers=headers["coach_a1"], json=_workout_payload(ids["member_a1"], sets=2)).json()
    ex_id = w["exercises"][0]["id"]
    for s in (1, 2):
        client.put(
            f"/api/v1/workout-tracking/{w['id']}/sets",
            headers=headers["member_a1"],
            json={"exercise_id": ex_id, "set_number": s, "actual_reps": 10, "weight_kg": 40},
        )

    done1 = client.post(f"/api/v1/workout-tracking/{w['id']}/complete", headers=headers["member_a1"])
    assert done1.status_code == 200
    assert done1.json()["completed"] is True
    assert done1.json()["completion_percent"] == 100

    done2 = client.post(f"/api/v1/workout-tracking/{w['id']}/complete", headers=headers["member_a1"])
    assert done2.status_code == 200 and done2.json()["completed"] is True

    locked_set = client.put(
        f"/api/v1/workout-tracking/{w['id']}/sets",
        headers=headers["member_a1"],
        json={"exercise_id": ex_id, "set_number": 1, "actual_reps": 15, "weight_kg": 50},
    )
    assert locked_set.status_code == 409


def test_tc_be08_14_workout_and_set_schema_validation(workout_env):
    client, _sl, ids, headers = workout_env

    bad_w = _workout_payload(ids["member_a1"])
    bad_w["exercises"] = []
    assert client.post("/api/v1/workouts", headers=headers["coach_a1"], json=bad_w).status_code == 422

    bad_w2 = _workout_payload(ids["member_a1"], sets=0)
    assert client.post("/api/v1/workouts", headers=headers["coach_a1"], json=bad_w2).status_code == 422

    w = client.post("/api/v1/workouts", headers=headers["coach_a1"], json=_workout_payload(ids["member_a1"])).json()
    ex_id = w["exercises"][0]["id"]
    for bad_set in [
        {"exercise_id": ex_id, "set_number": 1, "actual_reps": 0, "weight_kg": 20},
        {"exercise_id": ex_id, "set_number": 1, "actual_reps": 10, "weight_kg": -5},
        {"exercise_id": ex_id, "set_number": 1, "actual_reps": 10, "weight_kg": 20, "extra": 1},
    ]:
        assert client.put(f"/api/v1/workout-tracking/{w['id']}/sets", headers=headers["member_a1"], json=bad_set).status_code == 422
