"""Regression tests for S3-M8 branch exercise packs, isolation, filtering, and snapshots."""

from copy import deepcopy
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.dependencies import get_current_user
from backend.main import app
from backend.models import Gym, GymSubscription, MembershipPlan, PlatformPlan, User, WorkoutPlan
from backend.models.WorkoutPlanModel import Exercise
from backend.time import today


@pytest.fixture()
def env():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    db = SessionLocal()

    plan = PlatformPlan(
        name="Starter", slug="starter", price=0, member_limit=50, coach_limit=10
    )
    gym_a = Gym(name="Gym A", address="Colombo", currency="LKR")
    gym_b = Gym(name="Gym B", address="Kandy", currency="LKR")
    db.add_all([plan, gym_a, gym_b])
    db.flush()

    db.add_all([
        GymSubscription(gym_id=gym_a.id, plan_id=plan.id, status="active"),
        GymSubscription(gym_id=gym_b.id, plan_id=plan.id, status="active"),
    ])

    users = {
        "owner": User(gym_id=gym_a.id, name="Owner A", email="oa@e.com", password_hash="x", role="owner"),
        "coach": User(gym_id=gym_a.id, name="Coach A", email="ca@e.com", password_hash="x", role="coach"),
        "member": User(gym_id=gym_a.id, name="Member A", email="ma@e.com", password_hash="x", role="member"),
        "admin": User(gym_id=None, name="Admin", email="ad@e.com", password_hash="x", role="platform_admin"),
        "other_owner": User(gym_id=gym_b.id, name="Owner B", email="ob@e.com", password_hash="x", role="owner"),
        "other_coach": User(gym_id=gym_b.id, name="Coach B", email="cb@e.com", password_hash="x", role="coach"),
    }
    db.add_all(users.values())
    db.commit()

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    def headers_for(role_key):
        return {"X-Test-User": role_key}

    def override_user(request=None):
        return users["owner"]

    # Route-level user selection via a simple header
    from fastapi import Request

    def _current_user(request: Request):
        key = request.headers.get("X-Test-User", "owner")
        return users[key]

    app.dependency_overrides[get_current_user] = _current_user

    sample = {
        "gym_id": gym_a.id,
        **{k: {"id": u.id, "headers": headers_for(k)} for k, u in users.items()},
    }

    yield client, db, sample

    app.dependency_overrides.clear()
    db.close()
    engine.dispose()


def pack_form(title="Gym strength pack"):
    return {
        "title": title,
        "category": "Strength",
        "duration_minutes": 50,
        "notes": "Branch custom pack",
        "exercises": [
            {
                "name": "Goblet Squat",
                "demo_key": "exercise-0043",
                "sets": 2,
                "reps": "10",
                "rest_seconds": 60,
                "instructions": "Keep chest tall.",
            }
        ],
    }


def test_owner_saves_and_updates_branch_packs_and_coach_can_read(env):
    client, _, sample = env
    owner = sample["owner"]["headers"]
    form = pack_form()

    created = client.post("/api/v1/exercise-packs", json=form, headers=owner)
    assert created.status_code == 201
    pack = created.json()
    path = f"/api/v1/exercise-packs/{pack['id']}"
    assert not pack["is_starter"]
    assert pack["gym_id"] == sample["gym_id"]
    assert pack["exercises"][0]["demo_key"] == "exercise-0043"

    assert client.get(path, headers=sample["coach"]["headers"]).json()["title"] == form["title"]

    form["category"] = "Custom strength"
    form["exercises"][0]["sets"] = 4
    updated = client.patch(path, json=form, headers=owner)
    assert updated.status_code == 200
    assert updated.json()["category"] == "Custom strength"
    assert updated.json()["exercises"][0]["sets"] == 4

    for role in ("coach", "member", "admin"):
        assert client.post("/api/v1/exercise-packs", json=form, headers=sample[role]["headers"]).status_code == 403
        assert client.patch(path, json=form, headers=sample[role]["headers"]).status_code == 403

    for role in ("member", "admin"):
        assert client.get("/api/v1/exercise-packs", headers=sample[role]["headers"]).status_code == 403
        assert client.get(path, headers=sample[role]["headers"]).status_code == 403

    for role in ("other_owner", "other_coach"):
        assert client.get(path, headers=sample[role]["headers"]).status_code == 404
        assert client.patch(path, json=form, headers=sample[role]["headers"]).status_code in (403, 404)

    assert client.get("/api/v1/exercise-packs/not-a-pack", headers=owner).status_code == 404


def test_pack_filters_and_pagination_include_starters_without_other_gyms(env):
    client, _, sample = env
    owner = sample["owner"]["headers"]

    for title in ("Gym pack one", "Gym pack two"):
        assert client.post("/api/v1/exercise-packs", json=pack_form(title), headers=owner).status_code == 201

    assert (
        client.post(
            "/api/v1/exercise-packs",
            json=pack_form("Other branch pack"),
            headers=sample["other_owner"]["headers"],
        ).status_code
        == 201
    )

    items = []
    for offset in (0, 3, 6, 9):
        page = client.get(f"/api/v1/exercise-packs?limit=3&offset={offset}", headers=owner).json()
        assert page["total"] == 10
        items.extend(page["items"])

    assert len({str(item["id"]) for item in items}) == 10
    assert all(item["title"] != "Other branch pack" for item in items)
    assert client.get("/api/v1/exercise-packs?source=gym", headers=owner).json()["total"] == 2
    assert client.get("/api/v1/exercise-packs?source=starter", headers=owner).json()["total"] == 8

    legs = client.get("/api/v1/exercise-packs?category=Legs", headers=owner).json()
    assert legs["total"] == 1 and legs["items"][0]["category"] == "Legs"
    assert client.get("/api/v1/exercise-packs?search=GYM%20PACK", headers=owner).json()["total"] == 2
    assert client.get("/api/v1/exercise-packs?offset=50", headers=owner).json()["items"] == []


@pytest.mark.parametrize(
    "change",
    [
        {"exercises": []},
        {"title": " "},
        {"duration_minutes": 0},
        {"exercises": [{"name": "Squat", "sets": 11, "reps": "10"}]},
    ],
)
def test_invalid_packs_cannot_be_saved(env, change):
    client, _, sample = env
    form = {**pack_form(), **change}
    assert client.post("/api/v1/exercise-packs", json=form, headers=sample["owner"]["headers"]).status_code == 422


def test_pack_edits_preserve_existing_workout_snapshots(env):
    client, db, sample = env
    owner = sample["owner"]["headers"]
    form = pack_form()
    created = client.post("/api/v1/exercise-packs", json=form, headers=owner).json()

    # Simulate an assigned workout snapshot copied from the pack
    workout = WorkoutPlan(
        gym_id=sample["gym_id"],
        coach_id=sample["coach"]["id"],
        member_id=sample["member"]["id"],
        title=created["title"],
        category=created["category"],
        scheduled_date=today(),
        duration_minutes=created["duration_minutes"],
    )
    db.add(workout)
    db.flush()
    db.add(
        Exercise(
            workout_plan_id=workout.id,
            position=0,
            name=created["exercises"][0]["name"],
            demo_key=created["exercises"][0]["demo_key"],
            sets=created["exercises"][0]["sets"],
            reps="8",
            rest_seconds=created["exercises"][0]["rest_seconds"],
        )
    )
    db.commit()

    # Owner edits the pack afterward
    form["title"] = "Changed gym pack"
    form["exercises"][0]["sets"] = 5
    assert client.patch(f"/api/v1/exercise-packs/{created['id']}", json=form, headers=owner).status_code == 200

    # Existing assigned workout snapshot remains unchanged
    saved_plan = db.query(WorkoutPlan).filter_by(id=workout.id).one()
    saved_ex = db.query(Exercise).filter_by(workout_plan_id=workout.id).one()
    assert saved_plan.title == "Gym strength pack"
    assert saved_ex.sets == 2
    assert saved_ex.reps == "8"
    assert saved_ex.demo_key == "exercise-0043"
