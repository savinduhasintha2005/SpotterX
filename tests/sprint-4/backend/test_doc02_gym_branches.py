"""Backend QA Doc 02 — Gym Setup, Multi-Branch Switching & Isolation (SPOT-340).

Covers all endpoints in backend/routers/GymRouter.py:
  - POST /api/v1/gyms
  - GET  /api/v1/gyms/branches
  - POST /api/v1/gyms/branches
  - POST /api/v1/gyms/branches/{gym_id}/select
  - GET  /api/v1/gyms/me
  - PATCH /api/v1/gyms/me
"""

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
    Gym,
    GymApplication,
    GymSubscription,
    MemberProfile,
    MembershipPlan,
    PlatformAudit,
    PlatformPlan,
    User,
)
from backend.security import create_token, hash_password
from backend.time import today


@pytest.fixture()
def gym_env():
    """Isolated SQLite DB with Owner A (+Coach/Member), Owner B, un-onboarded Owner C, and Admin."""
    tmpdir = tempfile.TemporaryDirectory()
    db_path = os.path.join(tmpdir.name, "doc02_gym.sqlite")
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
    pw_hash = hash_password("SpotterXGym123")
    with SessionLocal() as db:
        ensure_plans(db)
        free_plan = db.query(PlatformPlan).filter_by(slug="free").one()

        gym_a = Gym(name="Apex Colombo", address="Colombo 03", currency="LKR")
        gym_b = Gym(name="Peak Kandy", address="Kandy", currency="LKR")
        db.add_all([gym_a, gym_b])
        db.flush()

        owner_a = User(name="Owner A", email="ownera@doc02.com", role="owner", gym_id=gym_a.id, password_hash=pw_hash)
        owner_b = User(name="Owner B", email="ownerb@doc02.com", role="owner", gym_id=gym_b.id, password_hash=pw_hash)
        owner_c = User(name="Owner C", email="ownerc@doc02.com", role="owner", gym_id=None, password_hash=pw_hash)
        coach_a = User(name="Coach A", email="coacha@doc02.com", role="coach", gym_id=gym_a.id, password_hash=pw_hash)
        member_a = User(name="Member A", email="membera@doc02.com", role="member", gym_id=gym_a.id, password_hash=pw_hash)
        admin = User(name="Admin", email="admin@doc02.com", role="platform_admin", gym_id=None, password_hash=pw_hash)
        db.add_all([owner_a, owner_b, owner_c, coach_a, member_a, admin])
        db.flush()

        plan_a = MembershipPlan(gym_id=gym_a.id, name="Monthly", price=5000)
        db.add(plan_a)
        db.flush()

        db.add_all([
            GymApplication(
                gym_id=gym_a.id, owner_id=owner_a.id, requested_plan_id=free_plan.id,
                legal_name="Apex Colombo Pvt Ltd", business_email=owner_a.email, city="Colombo", status="verified",
            ),
            GymSubscription(
                gym_id=gym_a.id, plan_id=free_plan.id,
                member_limit=free_plan.member_limit, coach_limit=free_plan.coach_limit, status="active",
            ),
            GymApplication(
                gym_id=gym_b.id, owner_id=owner_b.id, requested_plan_id=free_plan.id,
                legal_name="Peak Kandy Pvt Ltd", business_email=owner_b.email, city="Kandy", status="verified",
            ),
            GymSubscription(
                gym_id=gym_b.id, plan_id=free_plan.id,
                member_limit=free_plan.member_limit, coach_limit=free_plan.coach_limit, status="active",
            ),
            CoachProfile(user_id=coach_a.id, specialty="Strength"),
            MemberProfile(
                user_id=member_a.id, coach_id=coach_a.id, membership_plan_id=plan_a.id,
                age=25, height_cm=172, weight_kg=70, target_weight_kg=68,
                fitness_goal="Strength", renewal_date=today(),
            ),
        ])
        db.commit()

        users = {
            "owner_a": owner_a,
            "owner_b": owner_b,
            "owner_c": owner_c,
            "coach_a": coach_a,
            "member_a": member_a,
            "admin": admin,
        }
        headers = {k: {"Authorization": "Bearer " + create_token(u)} for k, u in users.items()}
        ids = {"gym_a": gym_a.id, "gym_b": gym_b.id, "free_plan": free_plan.id, **{k: u.id for k, u in users.items()}}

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


def _gym_app_payload(free_plan_id: int, name="New Spotter Gym", website="https://spotterx.example.com"):
    return {
        "name": name,
        "address": "100 Galle Road, Colombo",
        "contact_phone": "0771234567",
        "description": "Full-service gym",
        "platform_plan_id": free_plan_id,
        "legal_name": f"{name} Pvt Ltd",
        "registration_number": "PV-2026",
        "business_email": "legal@doc02.com",
        "city": "Colombo",
        "country": "LK",
        "website": website,
        "owner_statement": "Verified local fitness facility.",
    }


def test_tc_be02_01_create_initial_gym_valid_application(gym_env):
    client, _, ids, headers = gym_env
    res = client.post("/api/v1/gyms", headers=headers["owner_c"], json=_gym_app_payload(ids["free_plan"]))
    assert res.status_code == 201
    body = res.json()
    assert body["gym"]["name"] == "New Spotter Gym"
    assert body["application"]["status"] == "pending_review"
    assert body["subscription"]["has_access"] is False


def test_tc_be02_02_create_gym_non_owner_rejected_403(gym_env):
    client, _, ids, headers = gym_env
    payload = _gym_app_payload(ids["free_plan"])
    assert client.post("/api/v1/gyms", headers=headers["coach_a"], json=payload).status_code == 403
    assert client.post("/api/v1/gyms", headers=headers["member_a"], json=payload).status_code == 403


def test_tc_be02_03_create_gym_validation_invalid_website_and_fields_422(gym_env):
    client, _, ids, headers = gym_env
    http_url = _gym_app_payload(ids["free_plan"], website="http://insecure.example.com")
    cred_url = _gym_app_payload(ids["free_plan"], website="https://user:pass@example.com")
    short_name = _gym_app_payload(ids["free_plan"], name="A")
    extra_field = {**_gym_app_payload(ids["free_plan"]), "unexpected": "bad"}
    for bad in (http_url, cred_url, short_name, extra_field):
        assert client.post("/api/v1/gyms", headers=headers["owner_c"], json=bad).status_code == 422


def test_tc_be02_04_list_branches_returns_owned_branches_with_accurate_counts(gym_env):
    client, _, ids, headers = gym_env
    res = client.get("/api/v1/gyms/branches", headers=headers["owner_a"])
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 1
    branch = body["items"][0]
    assert branch["id"] == ids["gym_a"]
    assert branch["member_count"] == 1
    assert branch["coach_count"] == 1
    assert branch["is_current"] is True
    assert branch["can_access_gym"] is True


def test_tc_be02_05_list_branches_non_owner_rejected_403(gym_env):
    client, _, _, headers = gym_env
    assert client.get("/api/v1/gyms/branches", headers=headers["coach_a"]).status_code == 403
    assert client.get("/api/v1/gyms/branches", headers=headers["member_a"]).status_code == 403
    assert client.get("/api/v1/gyms/branches", headers=headers["admin"]).status_code == 403


def test_tc_be02_06_create_additional_branch_preserves_active_branch(gym_env):
    client, _, ids, headers = gym_env
    created = client.post(
        "/api/v1/gyms/branches",
        headers=headers["owner_a"],
        json=_gym_app_payload(ids["free_plan"], name="Apex Galle"),
    )
    assert created.status_code == 201
    new_branch_id = created.json()["gym"]["id"]
    assert new_branch_id != ids["gym_a"]

    branches = client.get("/api/v1/gyms/branches", headers=headers["owner_a"]).json()
    assert branches["total"] == 2
    by_id = {b["id"]: b for b in branches["items"]}
    assert by_id[ids["gym_a"]]["is_current"] is True
    assert by_id[new_branch_id]["is_current"] is False


def test_tc_be02_07_create_branch_non_owner_rejected_403(gym_env):
    client, _, ids, headers = gym_env
    payload = _gym_app_payload(ids["free_plan"], name="Illegal Branch")
    assert client.post("/api/v1/gyms/branches", headers=headers["coach_a"], json=payload).status_code == 403
    assert client.post("/api/v1/gyms/branches", headers=headers["member_a"], json=payload).status_code == 403


def test_tc_be02_08_select_branch_switches_workspace_and_writes_audit_log(gym_env):
    client, SessionLocal, ids, headers = gym_env
    created = client.post(
        "/api/v1/gyms/branches",
        headers=headers["owner_a"],
        json=_gym_app_payload(ids["free_plan"], name="Apex Negombo"),
    ).json()
    b2_id = created["gym"]["id"]

    sw = client.post(f"/api/v1/gyms/branches/{b2_id}/select", headers=headers["owner_a"])
    assert sw.status_code == 200
    assert sw.json()["gym_id"] == b2_id

    with SessionLocal() as db:
        audit = db.query(PlatformAudit).filter_by(actor_id=ids["owner_a"], action="branch.selected", gym_id=b2_id).first()
        assert audit is not None

    back = client.post(f"/api/v1/gyms/branches/{ids['gym_a']}/select", headers=headers["owner_a"])
    assert back.status_code == 200
    assert back.json()["gym_id"] == ids["gym_a"]


def test_tc_be02_09_select_branch_foreign_or_nonexistent_returns_404(gym_env):
    client, _, ids, headers = gym_env
    assert client.post(f"/api/v1/gyms/branches/{ids['gym_b']}/select", headers=headers["owner_a"]).status_code == 404
    assert client.post("/api/v1/gyms/branches/99999/select", headers=headers["owner_a"]).status_code == 404
    assert client.post(f"/api/v1/gyms/branches/{ids['gym_a']}/select", headers=headers["coach_a"]).status_code == 403


def test_tc_be02_10_read_active_gym_me_allowed_for_owner_coach_member(gym_env):
    client, _, ids, headers = gym_env
    for role_key in ("owner_a", "coach_a", "member_a"):
        res = client.get("/api/v1/gyms/me", headers=headers[role_key])
        assert res.status_code == 200
        assert res.json()["id"] == ids["gym_a"]


def test_tc_be02_11_read_active_gym_me_denied_for_admin_and_owner_without_gym(gym_env):
    client, _, _, headers = gym_env
    assert client.get("/api/v1/gyms/me", headers=headers["admin"]).status_code == 403
    assert client.get("/api/v1/gyms/me", headers=headers["owner_c"]).status_code == 403


def test_tc_be02_12_update_active_gym_me_succeeds_for_owner(gym_env):
    client, _, _, headers = gym_env
    res = client.patch(
        "/api/v1/gyms/me",
        headers=headers["owner_a"],
        json={
            "name": "Apex Colombo Flagship",
            "address": "250 Duplication Rd",
            "contact_phone": "0112345678",
            "description": "Updated gym profile.",
        },
    )
    assert res.status_code == 200
    assert res.json()["name"] == "Apex Colombo Flagship"
    assert client.get("/api/v1/gyms/me", headers=headers["coach_a"]).json()["name"] == "Apex Colombo Flagship"


def test_tc_be02_13_update_active_gym_me_blocked_for_non_owner_and_pending_branch_403(gym_env):
    client, _, ids, headers = gym_env
    payload = {"name": "Unauthorized Edit", "address": "Colombo"}
    assert client.patch("/api/v1/gyms/me", headers=headers["coach_a"], json=payload).status_code == 403
    assert client.patch("/api/v1/gyms/me", headers=headers["member_a"], json=payload).status_code == 403

    # Create unverified pending branch & switch into it -> write must be blocked (subscription_required)
    pending_branch = client.post(
        "/api/v1/gyms/branches",
        headers=headers["owner_a"],
        json=_gym_app_payload(ids["free_plan"], name="Pending Branch"),
    ).json()["gym"]["id"]
    client.post(f"/api/v1/gyms/branches/{pending_branch}/select", headers=headers["owner_a"])
    gated = client.patch("/api/v1/gyms/me", headers=headers["owner_a"], json=payload)
    assert gated.status_code == 403


def test_tc_be02_14_update_active_gym_me_validation_and_branch_data_isolation(gym_env):
    client, SessionLocal, ids, headers = gym_env
    assert client.patch("/api/v1/gyms/me", headers=headers["owner_a"], json={"name": "X", "address": "Colombo"}).status_code == 422
    assert client.patch(
        "/api/v1/gyms/me",
        headers=headers["owner_a"],
        json={"name": "Valid Name", "address": "Colombo", "currency": "USD"},
    ).status_code == 422

    # Create verified second branch for Owner A and confirm Branch A1 member is isolated when switched to B2
    b2 = client.post(
        "/api/v1/gyms/branches",
        headers=headers["owner_a"],
        json=_gym_app_payload(ids["free_plan"], name="Verified Branch 2"),
    ).json()["gym"]["id"]
    with SessionLocal() as db:
        app_row = db.query(GymApplication).filter_by(gym_id=b2).one()
        sub_row = db.query(GymSubscription).filter_by(gym_id=b2).one()
        app_row.status = "verified"
        sub_row.status = "active"
        db.commit()

    assert client.get("/api/v1/members", headers=headers["owner_a"]).json()["total"] == 1
    client.post(f"/api/v1/gyms/branches/{b2}/select", headers=headers["owner_a"])
    assert client.get("/api/v1/members", headers=headers["owner_a"]).json()["total"] == 0
