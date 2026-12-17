"""Backend QA Doc 10 — Notifications, Schedule Requests, Support & Health/Migrations (SPOT-340).

Covers all endpoints in:
  - backend/routers/NotificationRouter.py (/api/v1/notifications*)
  - backend/main.py                       (/, /health, /health/db, SecurityMiddleware)
  - backend/migrations/versions/          (Alembic migration chain presence)
"""

from datetime import timedelta
import os
from pathlib import Path
import tempfile

os.environ.setdefault("SPOTTERX_ENV_FILE", "")
os.environ["APP_ENV"] = "testing"

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from backend.bootstrap import ensure_plans
from backend.database import Base, DatabaseConfigurationError, get_db
import backend.main as main_module
from backend.main import app
from backend.models import (
    CoachProfile,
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
def comms_env():
    """Isolated dual-gym SQLite DB for Comms, Support & Health QA."""
    tmpdir = tempfile.TemporaryDirectory()
    db_path = os.path.join(tmpdir.name, "doc10_comms.sqlite")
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
    pw_hash = hash_password("CommsPass123")
    cur = today()

    with SessionLocal() as db:
        ensure_plans(db)
        free_plan = db.query(PlatformPlan).filter_by(slug="free").one()

        gym_a = Gym(name="Alpha Gym", address="Colombo", currency="LKR")
        gym_b = Gym(name="Beta Gym", address="Kandy", currency="LKR")
        db.add_all([gym_a, gym_b])
        db.flush()

        admin = User(name="Platform Admin", email="admin@doc10.com", role="platform_admin", gym_id=None, password_hash=pw_hash)
        owner_a = User(name="Owner A", email="owner_a@doc10.com", role="owner", gym_id=gym_a.id, password_hash=pw_hash)
        coach_a1 = User(name="Coach A1", email="coach_a1@doc10.com", role="coach", gym_id=gym_a.id, password_hash=pw_hash)
        coach_a2 = User(name="Coach A2", email="coach_a2@doc10.com", role="coach", gym_id=gym_a.id, password_hash=pw_hash)
        member_a1 = User(name="Member A1", email="member_a1@doc10.com", role="member", gym_id=gym_a.id, password_hash=pw_hash)

        owner_b = User(name="Owner B", email="owner_b@doc10.com", role="owner", gym_id=gym_b.id, password_hash=pw_hash)
        coach_b1 = User(name="Coach B1", email="coach_b1@doc10.com", role="coach", gym_id=gym_b.id, password_hash=pw_hash)
        member_b1 = User(name="Member B1", email="member_b1@doc10.com", role="member", gym_id=gym_b.id, password_hash=pw_hash)

        db.add_all([admin, owner_a, coach_a1, coach_a2, member_a1, owner_b, coach_b1, member_b1])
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
                age=25, height_cm=175.0, weight_kg=74.0, target_weight_kg=72.0,
                fitness_goal="Strength", renewal_date=cur + timedelta(days=30),
            ),
            MemberProfile(
                user_id=member_b1.id, coach_id=coach_b1.id, membership_plan_id=plan_b.id,
                age=26, height_cm=168.0, weight_kg=64.0, target_weight_kg=62.0,
                fitness_goal="Endurance", renewal_date=cur + timedelta(days=30),
            ),
        ])
        db.commit()

        headers = {
            "admin": {"Authorization": "Bearer " + create_token(admin)},
            "owner_a": {"Authorization": "Bearer " + create_token(owner_a)},
            "coach_a1": {"Authorization": "Bearer " + create_token(coach_a1)},
            "coach_a2": {"Authorization": "Bearer " + create_token(coach_a2)},
            "member_a1": {"Authorization": "Bearer " + create_token(member_a1)},
            "owner_b": {"Authorization": "Bearer " + create_token(owner_b)},
            "member_b1": {"Authorization": "Bearer " + create_token(member_b1)},
        }
        ids = {
            "gym_a": gym_a.id,
            "gym_b": gym_b.id,
            "owner_a": owner_a.id,
            "coach_a1": coach_a1.id,
            "coach_a2": coach_a2.id,
            "member_a1": member_a1.id,
            "owner_b": owner_b.id,
            "coach_b1": coach_b1.id,
            "member_b1": member_b1.id,
        }

    def override_db():
        with SessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as client:
            yield client, SessionLocal, engine, ids, headers
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
        tmpdir.cleanup()


def test_tc_be10_01_list_notifications_summary_and_unread_filter(comms_env):
    client, SessionLocal, _eng, ids, headers = comms_env

    with SessionLocal() as db:
        db.add_all([
            Notification(user_id=ids["member_a1"], title="Read One", message="m1", is_read=True),
            Notification(user_id=ids["member_a1"], title="Unread One", message="m2", is_read=False),
            Notification(user_id=ids["member_a1"], title="Unread Two", message="m3", is_read=False),
            Notification(user_id=ids["member_b1"], title="Other User", message="m4", is_read=False),
        ])
        db.commit()

    sum1 = client.get("/api/v1/notifications/summary", headers=headers["member_a1"]).json()
    sum2 = client.get("/api/v1/notifications/unread-count", headers=headers["member_a1"]).json()
    assert sum1 == sum2 == {"unread": 2, "unread_count": 2}

    all_items = client.get("/api/v1/notifications", headers=headers["member_a1"]).json()
    unread_items = client.get("/api/v1/notifications?unread_only=true", headers=headers["member_a1"]).json()
    assert len(all_items) == 3
    assert len(unread_items) == 2
    assert all(n["user_id"] == ids["member_a1"] for n in all_items)


def test_tc_be10_02_mark_single_notification_read_and_ownership(comms_env):
    client, SessionLocal, _eng, ids, headers = comms_env

    with SessionLocal() as db:
        n1 = Notification(user_id=ids["member_a1"], title="Mine", message="Hello", is_read=False)
        n2 = Notification(user_id=ids["member_b1"], title="Theirs", message="Hidden", is_read=False)
        db.add_all([n1, n2])
        db.commit()
        n1_id, n2_id = n1.id, n2.id

    res = client.patch(f"/api/v1/notifications/{n1_id}/read", headers=headers["member_a1"])
    assert res.status_code == 200 and res.json()["is_read"] is True
    assert client.get("/api/v1/notifications/summary", headers=headers["member_a1"]).json()["unread"] == 0

    assert client.patch(f"/api/v1/notifications/{n2_id}/read", headers=headers["member_a1"]).status_code == 403
    assert client.patch("/api/v1/notifications/999999/read", headers=headers["member_a1"]).status_code == 404


def test_tc_be10_03_mark_all_notifications_read(comms_env):
    client, SessionLocal, _eng, ids, headers = comms_env

    with SessionLocal() as db:
        db.add_all([
            Notification(user_id=ids["member_a1"], title="U1", message="1", is_read=False),
            Notification(user_id=ids["member_a1"], title="U2", message="2", is_read=False),
            Notification(user_id=ids["owner_a"], title="Owner U1", message="3", is_read=False),
        ])
        db.commit()

    res = client.post("/api/v1/notifications/read-all", headers=headers["member_a1"])
    assert res.status_code == 200
    assert res.json() == {"marked_read": 2, "unread": 0, "unread_count": 0}
    assert client.get("/api/v1/notifications/summary", headers=headers["owner_a"]).json()["unread"] == 1


def test_tc_be10_04_member_create_schedule_request_and_rbac(comms_env):
    client, SessionLocal, ids, headers = comms_env[:2] + comms_env[3:]

    payload = {"coach_id": ids["coach_a1"], "gym_id": ids["gym_a"], "goal": "Strength Block", "days_per_week": 4, "notes": "Evening"}
    assert client.post("/api/v1/notifications/schedule-requests", headers=headers["owner_a"], json=payload).status_code == 403
    assert client.post("/api/v1/notifications/schedule-requests", headers=headers["coach_a1"], json=payload).status_code == 403

    created = client.post("/api/v1/notifications/schedule-requests", headers=headers["member_a1"], json=payload)
    assert created.status_code == 201
    body = created.json()
    assert body["schedule_request"]["status"] == "pending"
    assert body["notification"]["user_id"] == ids["coach_a1"]
    assert body["notification"]["title"] == "New schedule request"


def test_tc_be10_05_schedule_request_guards_branch_coach_and_duplicate(comms_env):
    client, _sl, _eng, ids, headers = comms_env

    wrong_gym = {"coach_id": ids["coach_a1"], "gym_id": ids["gym_b"], "goal": "Gain", "days_per_week": 3, "notes": ""}
    wrong_coach = {"coach_id": ids["coach_a2"], "gym_id": ids["gym_a"], "goal": "Gain", "days_per_week": 3, "notes": ""}
    assert client.post("/api/v1/notifications/schedule-requests", headers=headers["member_a1"], json=wrong_gym).status_code == 403
    assert client.post("/api/v1/notifications/schedule-requests", headers=headers["member_a1"], json=wrong_coach).status_code == 403

    ok_payload = {"coach_id": ids["coach_a1"], "gym_id": ids["gym_a"], "goal": "Gain", "days_per_week": 3, "notes": ""}
    assert client.post("/api/v1/notifications/schedule-requests", headers=headers["member_a1"], json=ok_payload).status_code == 201
    dup = client.post("/api/v1/notifications/schedule-requests", headers=headers["member_a1"], json=ok_payload)
    assert dup.status_code == 409


def test_tc_be10_06_list_schedule_requests_role_scoping(comms_env):
    client, _sl, _eng, ids, headers = comms_env

    client.post(
        "/api/v1/notifications/schedule-requests",
        headers=headers["member_a1"],
        json={"coach_id": ids["coach_a1"], "gym_id": ids["gym_a"], "goal": "Alpha Goal", "days_per_week": 4, "notes": ""},
    )
    client.post(
        "/api/v1/notifications/schedule-requests",
        headers=headers["member_b1"],
        json={"coach_id": ids["coach_b1"], "gym_id": ids["gym_b"], "goal": "Beta Goal", "days_per_week": 3, "notes": ""},
    )

    for role in ("owner_a", "coach_a1", "member_a1"):
        res = client.get("/api/v1/notifications/schedule-requests", headers=headers[role])
        assert res.status_code == 200
        data = res.json()
        assert data["total"] == 1
        assert data["items"][0]["goal"] == "Alpha Goal"
        assert data["items"][0]["member_name"] == "Member A1"
        assert data["items"][0]["coach_name"] == "Coach A1"

    assert client.get("/api/v1/notifications/schedule-requests", headers=headers["coach_a2"]).json()["total"] == 0


def test_tc_be10_07_coach_decide_schedule_request_lifecycle(comms_env):
    client, SessionLocal, _eng, ids, headers = comms_env

    req_id = client.post(
        "/api/v1/notifications/schedule-requests",
        headers=headers["member_a1"],
        json={"coach_id": ids["coach_a1"], "gym_id": ids["gym_a"], "goal": "Cut", "days_per_week": 5, "notes": ""},
    ).json()["schedule_request"]["id"]

    assert client.patch(f"/api/v1/notifications/schedule-requests/{req_id}", headers=headers["owner_a"], json={"status": "accepted"}).status_code == 403
    assert client.patch(f"/api/v1/notifications/schedule-requests/{req_id}", headers=headers["member_a1"], json={"status": "accepted"}).status_code == 403
    assert client.patch(f"/api/v1/notifications/schedule-requests/{req_id}", headers=headers["coach_a2"], json={"status": "accepted"}).status_code == 404

    accepted = client.patch(f"/api/v1/notifications/schedule-requests/{req_id}", headers=headers["coach_a1"], json={"status": "accepted"})
    assert accepted.status_code == 200 and accepted.json()["status"] == "accepted"

    same_again = client.patch(f"/api/v1/notifications/schedule-requests/{req_id}", headers=headers["coach_a1"], json={"status": "accepted"})
    assert same_again.status_code == 200

    flip = client.patch(f"/api/v1/notifications/schedule-requests/{req_id}", headers=headers["coach_a1"], json={"status": "declined"})
    assert flip.status_code == 409

    with SessionLocal() as db:
        assert db.query(Notification).filter_by(user_id=ids["member_a1"], title="Schedule request accepted").first() is not None


def test_tc_be10_08_submit_support_ticket_and_branch_guard(comms_env):
    client, _sl, _eng, ids, headers = comms_env

    wrong_gym = {"gym_id": ids["gym_b"], "subject": "App help", "message": "Need help"}
    assert client.post("/api/v1/notifications/support", headers=headers["member_a1"], json=wrong_gym).status_code == 403

    res = client.post(
        "/api/v1/notifications/support",
        headers=headers["member_a1"],
        json={"gym_id": ids["gym_a"], "subject": "Billing Question", "message": "Please check invoice."},
    )
    assert res.status_code == 201
    body = res.json()
    assert body["ticket"]["status"] == "open"
    assert body["notification"]["user_id"] == ids["owner_a"]


def test_tc_be10_09_support_ticket_role_scoping(comms_env):
    client, _sl, _eng, ids, headers = comms_env

    client.post("/api/v1/notifications/support", headers=headers["member_a1"], json={"gym_id": ids["gym_a"], "subject": "M1 Help", "message": "Hi"})
    client.post("/api/v1/notifications/support", headers=headers["coach_a1"], json={"gym_id": ids["gym_a"], "subject": "C1 Help", "message": "Hi"})
    client.post("/api/v1/notifications/support", headers=headers["member_b1"], json={"gym_id": ids["gym_b"], "subject": "B1 Help", "message": "Hi"})

    m1 = client.get("/api/v1/notifications/support", headers=headers["member_a1"]).json()
    assert m1["total"] == 1 and m1["items"][0]["subject"] == "M1 Help"

    oa = client.get("/api/v1/notifications/support", headers=headers["owner_a"]).json()
    assert oa["total"] == 2 and {t["subject"] for t in oa["items"]} == {"M1 Help", "C1 Help"}

    adm = client.get("/api/v1/notifications/support", headers=headers["admin"]).json()
    assert adm["total"] == 3


def test_tc_be10_10_owner_reply_to_support_ticket_and_rbac(comms_env):
    client, _sl, _eng, ids, headers = comms_env

    tid = client.post(
        "/api/v1/notifications/support",
        headers=headers["member_a1"],
        json={"gym_id": ids["gym_a"], "subject": "Locker Issue", "message": "Broken key"},
    ).json()["ticket"]["id"]

    assert client.post(f"/api/v1/notifications/support/{tid}/reply", headers=headers["coach_a1"], json={"reply": "No"}).status_code == 403
    assert client.post(f"/api/v1/notifications/support/{tid}/reply", headers=headers["member_a1"], json={"reply": "No"}).status_code == 403
    assert client.post(f"/api/v1/notifications/support/{tid}/reply", headers=headers["owner_b"], json={"reply": "Cross"}).status_code == 404

    rep = client.post(f"/api/v1/notifications/support/{tid}/reply", headers=headers["owner_a"], json={"reply": "Key replaced."})
    assert rep.status_code == 201
    assert rep.json()["ticket"]["status"] == "answered"
    assert rep.json()["notification"]["user_id"] == ids["member_a1"]

    idem = client.post(f"/api/v1/notifications/support/{tid}/reply", headers=headers["owner_a"], json={"reply": "Key replaced."})
    assert idem.status_code == 201 and idem.json()["notification"] is None


def test_tc_be10_11_platform_admin_reply_to_support_ticket(comms_env):
    client, _sl, _eng, ids, headers = comms_env

    tid = client.post(
        "/api/v1/notifications/support",
        headers=headers["member_b1"],
        json={"gym_id": ids["gym_b"], "subject": "Portal Bug", "message": "Need review"},
    ).json()["ticket"]["id"]

    rep = client.post(f"/api/v1/notifications/support/{tid}/reply", headers=headers["admin"], json={"reply": "Resolved by platform team."})
    assert rep.status_code == 201
    assert rep.json()["ticket"]["status"] == "answered"
    assert rep.json()["notification"]["user_id"] == ids["member_b1"]


def test_tc_be10_12_comms_schema_validation_and_strict_fields(comms_env):
    client, _sl, _eng, ids, headers = comms_env

    assert client.post(
        "/api/v1/notifications/schedule-requests",
        headers=headers["member_a1"],
        json={"coach_id": ids["coach_a1"], "gym_id": ids["gym_a"], "goal": "Fit", "days_per_week": 0, "notes": ""},
    ).status_code == 422
    assert client.post(
        "/api/v1/notifications/schedule-requests",
        headers=headers["member_a1"],
        json={"coach_id": ids["coach_a1"], "gym_id": ids["gym_a"], "goal": "", "days_per_week": 3, "extra": 1},
    ).status_code == 422
    assert client.post(
        "/api/v1/notifications/support",
        headers=headers["member_a1"],
        json={"gym_id": ids["gym_a"], "subject": "", "message": "Body"},
    ).status_code == 422
    assert client.patch(
        "/api/v1/notifications/schedule-requests/1",
        headers=headers["coach_a1"],
        json={"status": "maybe"},
    ).status_code == 422


def test_tc_be10_13_health_endpoints_and_security_headers(comms_env):
    client, _sl, _eng, _ids, _headers = comms_env

    r_root = client.get("/")
    r_health = client.get("/health")
    assert r_root.status_code == 200 and r_root.json()["status"] == "ok"
    assert r_health.status_code == 200 and r_health.json() == {"status": "ok"}
    assert r_health.headers.get("x-content-type-options") == "nosniff"
    assert r_health.headers.get("x-frame-options") == "DENY"


def test_tc_be10_14_health_db_connectivity_error_handling_and_migrations(comms_env, monkeypatch):
    client, _sl, engine, _ids, _headers = comms_env

    monkeypatch.setattr(main_module, "get_engine", lambda: engine)
    ok = client.get("/health/db")
    assert ok.status_code == 200 and ok.json() == {"status": "ok", "database": "connected"}

    def _raise_config():
        raise DatabaseConfigurationError("missing url")

    monkeypatch.setattr(main_module, "get_engine", _raise_config)
    down = client.get("/health/db")
    assert down.status_code == 503

    versions_dir = Path(__file__).resolve().parents[3] / "backend" / "migrations" / "versions"
    migration_files = [p for p in versions_dir.glob("*.py") if p.name != "__init__.py"]
    assert len(migration_files) >= 1
