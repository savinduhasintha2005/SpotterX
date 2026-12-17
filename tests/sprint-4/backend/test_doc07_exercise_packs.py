"""Backend QA Doc 07 — Branch Exercise Packs & Snapshots (SPOT-340).

Covers all endpoints in backend/routers/ExercisePackRouter.py (/api/v1/exercise-packs*).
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
    ExercisePack,
    Gym,
    GymApplication,
    GymSubscription,
    MemberProfile,
    MembershipPlan,
    PlatformPlan,
    User,
)
from backend.security import create_token, hash_password
from backend.time import today


@pytest.fixture()
def packs_env():
    """Isolated dual-gym SQLite DB for Exercise Pack & Snapshot QA."""
    tmpdir = tempfile.TemporaryDirectory()
    db_path = os.path.join(tmpdir.name, "doc07_packs.sqlite")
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
    pw_hash = hash_password("PackPass123")
    cur = today()

    with SessionLocal() as db:
        ensure_plans(db)
        free_plan = db.query(PlatformPlan).filter_by(slug="free").one()

        gym_a = Gym(name="Alpha Gym", address="Colombo", currency="LKR")
        gym_b = Gym(name="Beta Gym", address="Kandy", currency="LKR")
        db.add_all([gym_a, gym_b])
        db.flush()

        owner_a = User(name="Owner A", email="owner_a@doc07.com", role="owner", gym_id=gym_a.id, password_hash=pw_hash)
        coach_a = User(name="Coach A", email="coach_a@doc07.com", role="coach", gym_id=gym_a.id, password_hash=pw_hash)
        member_a = User(name="Member A", email="member_a@doc07.com", role="member", gym_id=gym_a.id, password_hash=pw_hash)
        owner_b = User(name="Owner B", email="owner_b@doc07.com", role="owner", gym_id=gym_b.id, password_hash=pw_hash)
        db.add_all([owner_a, coach_a, member_a, owner_b])
        db.flush()

        db.add_all([
            GymApplication(gym_id=gym_a.id, owner_id=owner_a.id, requested_plan_id=free_plan.id, legal_name="Alpha", business_email=owner_a.email, city="Colombo", status="verified"),
            GymSubscription(gym_id=gym_a.id, plan_id=free_plan.id, member_limit=20, coach_limit=5, status="active"),
            GymApplication(gym_id=gym_b.id, owner_id=owner_b.id, requested_plan_id=free_plan.id, legal_name="Beta", business_email=owner_b.email, city="Kandy", status="verified"),
            GymSubscription(gym_id=gym_b.id, plan_id=free_plan.id, member_limit=20, coach_limit=5, status="active"),
        ])

        plan_a = MembershipPlan(gym_id=gym_a.id, name="Standard", price=5000, duration_days=30, is_active=True)
        db.add(plan_a)
        db.flush()
        db.add_all([
            CoachProfile(user_id=coach_a.id, specialty="Strength", bio="A"),
            MemberProfile(
                user_id=member_a.id, coach_id=coach_a.id, membership_plan_id=plan_a.id,
                age=25, height_cm=175.0, weight_kg=74.0, target_weight_kg=72.0,
                fitness_goal="Strength", renewal_date=cur + timedelta(days=30),
            ),
        ])

        pack_a = ExercisePack(
            gym_id=gym_a.id, created_by=owner_a.id, title="Alpha Chest Day", category="Push",
            duration_minutes=45, notes="Branch chest",
            exercises=[{"name": "Flat Bench", "demo_key": "exercise-0001", "sets": 4, "reps": "8", "rest_seconds": 90, "instructions": "Pause"}],
        )
        pack_b = ExercisePack(
            gym_id=gym_b.id, created_by=owner_b.id, title="Beta Secret Pack", category="Legs",
            duration_minutes=50, notes="Private Beta",
            exercises=[{"name": "Squat", "demo_key": "exercise-0041", "sets": 3, "reps": "8", "rest_seconds": 120, "instructions": "Deep"}],
        )
        db.add_all([pack_a, pack_b])
        db.commit()

        headers = {
            "owner_a": {"Authorization": "Bearer " + create_token(owner_a)},
            "coach_a": {"Authorization": "Bearer " + create_token(coach_a)},
            "member_a": {"Authorization": "Bearer " + create_token(member_a)},
            "owner_b": {"Authorization": "Bearer " + create_token(owner_b)},
        }
        ids = {
            "gym_a": gym_a.id,
            "gym_b": gym_b.id,
            "owner_a": owner_a.id,
            "member_a": member_a.id,
            "pack_a": pack_a.id,
            "pack_b": pack_b.id,
        }

    def override_db():
        with SessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as client:
            yield client, ids, headers
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
        tmpdir.cleanup()


def _pack_payload(title="Custom Pull Pack", category="Pull"):
    return {
        "title": title,
        "category": category,
        "duration_minutes": 40,
        "notes": "Controlled tempo",
        "exercises": [
            {"name": "Barbell Row", "demo_key": "exercise-0021", "sets": 3, "reps": "10", "rest_seconds": 60, "instructions": "Flat back"},
        ],
    }


def test_tc_be07_01_list_starter_and_gym_packs_with_rbac(packs_env):
    client, ids, headers = packs_env

    assert client.get("/api/v1/exercise-packs", headers=headers["member_a"]).status_code == 403

    for role in ("owner_a", "coach_a"):
        res = client.get("/api/v1/exercise-packs", headers=headers[role])
        assert res.status_code == 200
        body = res.json()
        assert body["total"] == 9
        gym_rows = [p for p in body["items"] if not p["is_starter"]]
        starter_rows = [p for p in body["items"] if p["is_starter"]]
        assert len(gym_rows) == 1 and gym_rows[0]["id"] == ids["pack_a"]
        assert len(starter_rows) == 8


def test_tc_be07_02_filter_source_category_search_and_pagination(packs_env):
    client, _ids, headers = packs_env

    gym_only = client.get("/api/v1/exercise-packs?source=gym", headers=headers["coach_a"]).json()
    assert gym_only["total"] == 1 and gym_only["items"][0]["title"] == "Alpha Chest Day"

    starter_only = client.get("/api/v1/exercise-packs?source=starter", headers=headers["coach_a"]).json()
    assert starter_only["total"] == 8 and all(p["is_starter"] for p in starter_only["items"])

    by_cat = client.get("/api/v1/exercise-packs?category=Push", headers=headers["owner_a"]).json()
    assert {p["title"] for p in by_cat["items"]} == {"Alpha Chest Day", "Push Hypertrophy"}

    by_search = client.get("/api/v1/exercise-packs?search=metabolic", headers=headers["coach_a"]).json()
    assert by_search["total"] == 1 and by_search["items"][0]["id"] == "starter-cardio-conditioning"

    page2 = client.get("/api/v1/exercise-packs?limit=2&offset=1", headers=headers["owner_a"]).json()
    assert page2["total"] == 9 and len(page2["items"]) == 2
    assert all(p["is_starter"] for p in page2["items"])


def test_tc_be07_03_owner_create_custom_pack(packs_env):
    client, ids, headers = packs_env

    res = client.post("/api/v1/exercise-packs", headers=headers["owner_a"], json=_pack_payload())
    assert res.status_code == 201
    body = res.json()
    assert body["gym_id"] == ids["gym_a"]
    assert body["created_by"] == ids["owner_a"]
    assert body["is_starter"] is False
    assert body["exercises"][0]["name"] == "Barbell Row"


def test_tc_be07_04_coach_and_member_blocked_from_writes(packs_env):
    client, ids, headers = packs_env

    for role in ("coach_a", "member_a"):
        assert client.post("/api/v1/exercise-packs", headers=headers[role], json=_pack_payload()).status_code == 403
        assert client.patch(
            f"/api/v1/exercise-packs/{ids['pack_a']}",
            headers=headers[role],
            json=_pack_payload("Blocked Edit"),
        ).status_code == 403


def test_tc_be07_05_read_starter_and_custom_packs_by_id(packs_env):
    client, ids, headers = packs_env

    starter = client.get("/api/v1/exercise-packs/starter-full-body", headers=headers["coach_a"])
    assert starter.status_code == 200 and starter.json()["is_starter"] is True

    custom = client.get(f"/api/v1/exercise-packs/{ids['pack_a']}", headers=headers["coach_a"])
    assert custom.status_code == 200 and custom.json()["title"] == "Alpha Chest Day"

    assert client.get("/api/v1/exercise-packs/starter-unknown", headers=headers["owner_a"]).status_code == 404
    assert client.get("/api/v1/exercise-packs/not-an-id", headers=headers["owner_a"]).status_code == 404


def test_tc_be07_06_cross_gym_pack_isolation(packs_env):
    client, ids, headers = packs_env

    for role in ("owner_a", "coach_a"):
        assert client.get(f"/api/v1/exercise-packs/{ids['pack_b']}", headers=headers[role]).status_code == 404

    assert client.patch(
        f"/api/v1/exercise-packs/{ids['pack_b']}",
        headers=headers["owner_a"],
        json=_pack_payload("Hijack"),
    ).status_code == 404


def test_tc_be07_07_owner_update_custom_pack(packs_env):
    client, ids, headers = packs_env

    updated = client.patch(
        f"/api/v1/exercise-packs/{ids['pack_a']}",
        headers=headers["owner_a"],
        json=_pack_payload("Alpha Upper v2", "Upper body"),
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Alpha Upper v2"
    assert updated.json()["category"] == "Upper body"

    assert client.patch(
        "/api/v1/exercise-packs/999999",
        headers=headers["owner_a"],
        json=_pack_payload(),
    ).status_code == 404


def test_tc_be07_08_starter_pack_immutable_on_patch(packs_env):
    client, _ids, headers = packs_env

    res = client.patch(
        "/api/v1/exercise-packs/starter-full-body",
        headers=headers["owner_a"],
        json=_pack_payload("Attempt Edit Starter"),
    )
    assert res.status_code == 422


def test_tc_be07_09_assigned_workout_snapshot_isolated_from_pack_edits(packs_env):
    client, ids, headers = packs_env

    pack = client.get(f"/api/v1/exercise-packs/{ids['pack_a']}", headers=headers["coach_a"]).json()
    workout = client.post(
        "/api/v1/workouts",
        headers=headers["coach_a"],
        json={
            "member_id": ids["member_a"],
            "scheduled_date": today().isoformat(),
            "title": pack["title"],
            "category": pack["category"],
            "duration_minutes": pack["duration_minutes"],
            "notes": pack["notes"],
            "exercises": pack["exercises"],
        },
    )
    assert workout.status_code == 201
    wid = workout.json()["id"]

    client.patch(
        f"/api/v1/exercise-packs/{ids['pack_a']}",
        headers=headers["owner_a"],
        json=_pack_payload("Changed Branch Pack Title", "Pull"),
    )

    fetched = client.get(f"/api/v1/workouts/{wid}", headers=headers["coach_a"]).json()
    assert fetched["title"] == "Alpha Chest Day"
    assert fetched["exercises"][0]["name"] == "Flat Bench"


def test_tc_be07_10_pack_schema_validation_and_strict_fields(packs_env):
    client, _ids, headers = packs_env

    bad_payloads = [
        {"title": "Empty", "category": "Push", "duration_minutes": 40, "exercises": []},
        {"title": "Bad Demo Key", "category": "Push", "duration_minutes": 40, "exercises": [{"name": "Press", "demo_key": "BAD KEY!", "sets": 3, "reps": "10"}]},
        {"title": "Too Many Sets", "category": "Push", "duration_minutes": 40, "exercises": [{"name": "Press", "sets": 11, "reps": "10"}]},
        {"title": "Too Short", "category": "Push", "duration_minutes": 2, "exercises": [{"name": "Press", "sets": 3, "reps": "10"}]},
        {**_pack_payload(), "is_starter": True},
    ]
    for bad in bad_payloads:
        assert client.post("/api/v1/exercise-packs", headers=headers["owner_a"], json=bad).status_code == 422
