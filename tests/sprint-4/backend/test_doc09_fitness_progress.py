"""Backend QA Doc 09 — Fitness Progress, Measurements & BMI Sync (SPOT-340).

Covers all endpoints in backend/routers/FitnessProgressRouter.py (/api/v1/progress*).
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
    FitnessProgress,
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
def progress_env():
    """Isolated dual-gym SQLite DB for Fitness Progress & BMI Sync QA."""
    tmpdir = tempfile.TemporaryDirectory()
    db_path = os.path.join(tmpdir.name, "doc09_progress.sqlite")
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
    pw_hash = hash_password("ProgressPass123")
    cur = today()
    joined = cur - timedelta(days=30)

    with SessionLocal() as db:
        ensure_plans(db)
        free_plan = db.query(PlatformPlan).filter_by(slug="free").one()

        gym_a = Gym(name="Alpha Gym", address="Colombo", currency="LKR")
        gym_b = Gym(name="Beta Gym", address="Kandy", currency="LKR")
        db.add_all([gym_a, gym_b])
        db.flush()

        owner_a = User(name="Owner A", email="owner_a@doc09.com", role="owner", gym_id=gym_a.id, password_hash=pw_hash)
        coach_a1 = User(name="Coach A1", email="coach_a1@doc09.com", role="coach", gym_id=gym_a.id, password_hash=pw_hash)
        coach_a2 = User(name="Coach A2", email="coach_a2@doc09.com", role="coach", gym_id=gym_a.id, password_hash=pw_hash)
        member_a1 = User(name="Member A1", email="member_a1@doc09.com", role="member", gym_id=gym_a.id, joined_on=joined, password_hash=pw_hash)
        member_a2 = User(name="Member A2", email="member_a2@doc09.com", role="member", gym_id=gym_a.id, joined_on=joined, password_hash=pw_hash)

        owner_b = User(name="Owner B", email="owner_b@doc09.com", role="owner", gym_id=gym_b.id, password_hash=pw_hash)
        coach_b1 = User(name="Coach B1", email="coach_b1@doc09.com", role="coach", gym_id=gym_b.id, password_hash=pw_hash)
        member_b1 = User(name="Member B1", email="member_b1@doc09.com", role="member", gym_id=gym_b.id, joined_on=joined, password_hash=pw_hash)

        db.add_all([owner_a, coach_a1, coach_a2, member_a1, member_a2, owner_b, coach_b1, member_b1])
        db.flush()

        db.add_all([
            GymApplication(gym_id=gym_a.id, owner_id=owner_a.id, requested_plan_id=free_plan.id, legal_name="Alpha", business_email=owner_a.email, city="Colombo", status="verified"),
            GymSubscription(gym_id=gym_a.id, plan_id=free_plan.id, member_limit=20, coach_limit=5, status="active"),
            GymApplication(gym_id=gym_b.id, owner_id=owner_b.id, requested_plan_id=free_plan.id, legal_name="Beta", business_email=owner_b.email, city="Kandy", status="verified"),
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
                age=25, height_cm=175.0, weight_kg=75.0, target_weight_kg=70.0,
                fitness_goal="Cut", renewal_date=cur + timedelta(days=30),
            ),
            MemberProfile(
                user_id=member_a2.id, coach_id=coach_a2.id, membership_plan_id=plan_a.id,
                age=29, height_cm=180.0, weight_kg=85.0, target_weight_kg=80.0,
                fitness_goal="Strength", renewal_date=cur + timedelta(days=30),
            ),
            MemberProfile(
                user_id=member_b1.id, coach_id=coach_b1.id, membership_plan_id=plan_b.id,
                age=26, height_cm=168.0, weight_kg=64.0, target_weight_kg=60.0,
                fitness_goal="Endurance", renewal_date=cur + timedelta(days=30),
            ),
        ])

        e_old = FitnessProgress(member_id=member_a1.id, recorded_on=joined, weight_kg=78.0, height_cm=175.0, notes="Week 1")
        e_mid = FitnessProgress(member_id=member_a1.id, recorded_on=cur - timedelta(days=10), weight_kg=75.0, height_cm=175.0, notes="Mid check")
        db.add_all([e_old, e_mid])
        db.commit()

        headers = {
            "owner_a": {"Authorization": "Bearer " + create_token(owner_a)},
            "coach_a1": {"Authorization": "Bearer " + create_token(coach_a1)},
            "coach_a2": {"Authorization": "Bearer " + create_token(coach_a2)},
            "member_a1": {"Authorization": "Bearer " + create_token(member_a1)},
            "member_a2": {"Authorization": "Bearer " + create_token(member_a2)},
        }
        ids = {
            "member_a1": member_a1.id,
            "member_a2": member_a2.id,
            "member_b1": member_b1.id,
            "joined": joined,
            "e_old": e_old.id,
            "e_mid": e_mid.id,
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


def test_tc_be09_01_chronological_history_and_bmi(progress_env):
    client, _sl, ids, headers = progress_env

    for role in ("owner_a", "coach_a1", "member_a1"):
        res = client.get(f"/api/v1/progress/{ids['member_a1']}", headers=headers[role])
        assert res.status_code == 200
        items = res.json()
        assert len(items) == 2
        assert items[0]["recorded_on"] < items[1]["recorded_on"]
        assert items[0]["bmi"] == 25.5
        assert items[1]["bmi"] == 24.5


def test_tc_be09_02_progress_history_isolation(progress_env):
    client, _sl, ids, headers = progress_env

    assert client.get(f"/api/v1/progress/{ids['member_a1']}", headers=headers["coach_a2"]).status_code == 404
    assert client.get(f"/api/v1/progress/{ids['member_a1']}", headers=headers["member_a2"]).status_code == 404
    assert client.get(f"/api/v1/progress/{ids['member_b1']}", headers=headers["owner_a"]).status_code == 404


def test_tc_be09_03_member_self_create_and_staff_blocked(progress_env):
    client, SessionLocal, ids, headers = progress_env
    cur = today()

    payload = {"recorded_on": cur.isoformat(), "weight_kg": 72.5, "height_cm": 175.0, "notes": "Morning weigh-in"}
    assert client.post("/api/v1/progress", headers=headers["owner_a"], json=payload).status_code == 403
    assert client.post("/api/v1/progress", headers=headers["coach_a1"], json=payload).status_code == 403

    res = client.post("/api/v1/progress", headers=headers["member_a1"], json=payload)
    assert res.status_code == 201
    assert res.json()["bmi"] == 23.7

    with SessionLocal() as db:
        prof = db.get(MemberProfile, ids["member_a1"])
        assert prof.weight_kg == 72.5


def test_tc_be09_04_owner_create_member_progress_and_rbac(progress_env):
    client, SessionLocal, ids, headers = progress_env
    cur = today()

    payload = {"recorded_on": cur.isoformat(), "weight_kg": 82.0, "height_cm": 180.0, "notes": "Coach check-in"}
    assert client.post(f"/api/v1/progress/{ids['member_a2']}", headers=headers["coach_a2"], json=payload).status_code == 403
    assert client.post(f"/api/v1/progress/{ids['member_b1']}", headers=headers["owner_a"], json=payload).status_code == 404

    res = client.post(f"/api/v1/progress/{ids['member_a2']}", headers=headers["owner_a"], json=payload)
    assert res.status_code == 201 and res.json()["bmi"] == 25.3

    with SessionLocal() as db:
        assert db.get(MemberProfile, ids["member_a2"]).weight_kg == 82.0


def test_tc_be09_05_progress_date_window_validation(progress_env):
    client, _sl, ids, headers = progress_env
    cur = today()

    future = {"recorded_on": (cur + timedelta(days=1)).isoformat(), "weight_kg": 74.0, "height_cm": 175.0, "notes": "Future"}
    before_join = {"recorded_on": (ids["joined"] - timedelta(days=1)).isoformat(), "weight_kg": 74.0, "height_cm": 175.0, "notes": "Too early"}

    assert client.post("/api/v1/progress", headers=headers["member_a1"], json=future).status_code == 422
    assert client.post("/api/v1/progress", headers=headers["member_a1"], json=before_join).status_code == 422


def test_tc_be09_06_duplicate_date_rejected_409(progress_env):
    client, _sl, ids, headers = progress_env

    dup = {"recorded_on": (today() - timedelta(days=10)).isoformat(), "weight_kg": 74.0, "height_cm": 175.0, "notes": "Dup"}
    res = client.post("/api/v1/progress", headers=headers["member_a1"], json=dup)
    assert res.status_code == 409
    assert "already exists" in res.json()["detail"].lower()


def test_tc_be09_07_backdated_entry_does_not_overwrite_newer_profile(progress_env):
    client, SessionLocal, ids, headers = progress_env
    cur = today()

    client.post(
        "/api/v1/progress",
        headers=headers["member_a1"],
        json={"recorded_on": cur.isoformat(), "weight_kg": 71.0, "height_cm": 175.0, "notes": "Newest"},
    )
    backdated = client.post(
        "/api/v1/progress",
        headers=headers["member_a1"],
        json={"recorded_on": (cur - timedelta(days=20)).isoformat(), "weight_kg": 77.0, "height_cm": 175.0, "notes": "Old missed log"},
    )
    assert backdated.status_code == 201

    with SessionLocal() as db:
        assert db.get(MemberProfile, ids["member_a1"]).weight_kg == 71.0


def test_tc_be09_08_update_measurement_and_resync_profile(progress_env):
    client, SessionLocal, ids, headers = progress_env
    mid_date = (today() - timedelta(days=10)).isoformat()

    res = client.patch(
        f"/api/v1/progress/{ids['e_mid']}",
        headers=headers["member_a1"],
        json={"recorded_on": mid_date, "weight_kg": 73.0, "height_cm": 175.0, "notes": "Corrected"},
    )
    assert res.status_code == 200 and res.json()["bmi"] == 23.8

    with SessionLocal() as db:
        assert db.get(MemberProfile, ids["member_a1"]).weight_kg == 73.0

    owner_edit = client.patch(
        f"/api/v1/progress/{ids['member_a1']}/{ids['e_mid']}",
        headers=headers["owner_a"],
        json={"recorded_on": mid_date, "weight_kg": 72.0, "height_cm": 175.0, "notes": "Owner adjust"},
    )
    assert owner_edit.status_code == 200

    assert client.patch(
        f"/api/v1/progress/{ids['member_a1']}/{ids['e_mid']}",
        headers=headers["coach_a1"],
        json={"recorded_on": mid_date, "weight_kg": 70.0, "height_cm": 175.0, "notes": "Coach"},
    ).status_code == 403
    assert client.patch(
        f"/api/v1/progress/{ids['member_a2']}/{ids['e_mid']}",
        headers=headers["owner_a"],
        json={"recorded_on": mid_date, "weight_kg": 70.0, "height_cm": 175.0, "notes": "Wrong member"},
    ).status_code == 404


def test_tc_be09_09_patch_collision_on_existing_date_returns_409(progress_env):
    client, _sl, ids, headers = progress_env

    res = client.patch(
        f"/api/v1/progress/{ids['e_mid']}",
        headers=headers["member_a1"],
        json={"recorded_on": ids["joined"].isoformat(), "weight_kg": 74.0, "height_cm": 175.0, "notes": "Collide"},
    )
    assert res.status_code == 409


def test_tc_be09_10_delete_latest_rolls_back_profile_to_previous(progress_env):
    client, SessionLocal, ids, headers = progress_env

    assert client.delete(f"/api/v1/progress/{ids['member_a1']}/{ids['e_mid']}", headers=headers["coach_a1"]).status_code == 403

    deleted = client.delete(f"/api/v1/progress/{ids['member_a1']}/{ids['e_mid']}", headers=headers["member_a1"])
    assert deleted.status_code == 200 and deleted.json() == {"deleted": True, "id": ids["e_mid"]}

    with SessionLocal() as db:
        assert db.get(MemberProfile, ids["member_a1"]).weight_kg == 78.0


def test_tc_be09_11_delete_final_entry_def03_observed_behavior(progress_env):
    """Confirms known DEF-03 (Low): deleting the final measurement retains prior MemberProfile weight."""
    client, SessionLocal, ids, headers = progress_env

    client.delete(f"/api/v1/progress/{ids['member_a1']}/{ids['e_mid']}", headers=headers["owner_a"])
    final_del = client.delete(f"/api/v1/progress/{ids['member_a1']}/{ids['e_old']}", headers=headers["owner_a"])
    assert final_del.status_code == 200 and final_del.json()["deleted"] is True

    with SessionLocal() as db:
        assert db.query(FitnessProgress).filter_by(member_id=ids["member_a1"]).count() == 0
        # DEF-03 (Low): sync_latest_measurement leaves weight_kg=78.0 when newest is None
        assert db.get(MemberProfile, ids["member_a1"]).weight_kg == 78.0


def test_tc_be09_12_progress_schema_validation_and_strict_fields(progress_env):
    client, _sl, _ids, headers = progress_env
    cur = today().isoformat()

    for bad in [
        {"recorded_on": cur, "weight_kg": 15.0, "height_cm": 175.0, "notes": ""},
        {"recorded_on": cur, "weight_kg": 450.0, "height_cm": 175.0, "notes": ""},
        {"recorded_on": cur, "weight_kg": 70.0, "height_cm": 60.0, "notes": ""},
        {"recorded_on": cur, "weight_kg": 70.0, "height_cm": 260.0, "notes": ""},
        {"recorded_on": cur, "weight_kg": 70.0, "height_cm": 175.0, "bmi": 22.0},
    ]:
        assert client.post("/api/v1/progress", headers=headers["member_a1"], json=bad).status_code == 422
