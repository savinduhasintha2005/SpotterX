"""Backend QA Doc 06 — Daily Attendance & Role-Scoped Dashboards (SPOT-340).

Covers all endpoints in:
  - backend/routers/AttendanceRouter.py (/api/v1/attendance*)
  - backend/routers/DashboardRouter.py  (/api/v1/dashboard*)
"""

from datetime import timedelta
from decimal import Decimal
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
    Attendance,
    CoachProfile,
    Exercise,
    Gym,
    GymApplication,
    GymSubscription,
    MemberProfile,
    MembershipPlan,
    Payment,
    PlatformPlan,
    ScheduleRequest,
    User,
    WorkoutPlan,
    WorkoutSession,
)
from backend.security import create_token, hash_password
from backend.time import now, today


@pytest.fixture()
def dash_env():
    """Isolated dual-gym SQLite DB for Attendance & Dashboard QA."""
    tmpdir = tempfile.TemporaryDirectory()
    db_path = os.path.join(tmpdir.name, "doc06_dash.sqlite")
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
    pw_hash = hash_password("DashPass123")
    cur = today()

    with SessionLocal() as db:
        ensure_plans(db)
        free_plan = db.query(PlatformPlan).filter_by(slug="free").one()

        gym_a = Gym(name="Alpha Gym", address="Colombo", currency="LKR", member_limit=30)
        gym_b = Gym(name="Beta Gym", address="Galle", currency="LKR", member_limit=30)
        db.add_all([gym_a, gym_b])
        db.flush()

        admin = User(name="Admin", email="admin@doc06.com", role="platform_admin", gym_id=None, password_hash=pw_hash)
        owner_a = User(name="Owner A", email="owner_a@doc06.com", role="owner", gym_id=gym_a.id, password_hash=pw_hash)
        coach_a1 = User(name="Coach A1", email="coach_a1@doc06.com", role="coach", gym_id=gym_a.id, password_hash=pw_hash)
        coach_a2 = User(name="Coach A2", email="coach_a2@doc06.com", role="coach", gym_id=gym_a.id, password_hash=pw_hash)
        member_a1 = User(name="Amaya Silva", email="amaya@doc06.com", role="member", gym_id=gym_a.id, password_hash=pw_hash)
        member_a2 = User(name="Dinesh Perera", email="dinesh@doc06.com", role="member", gym_id=gym_a.id, password_hash=pw_hash)

        owner_b = User(name="Owner B", email="owner_b@doc06.com", role="owner", gym_id=gym_b.id, password_hash=pw_hash)
        coach_b1 = User(name="Coach B1", email="coach_b1@doc06.com", role="coach", gym_id=gym_b.id, password_hash=pw_hash)
        member_b1 = User(name="Beta Member", email="beta_m@doc06.com", role="member", gym_id=gym_b.id, password_hash=pw_hash)

        db.add_all([admin, owner_a, coach_a1, coach_a2, member_a1, member_a2, owner_b, coach_b1, member_b1])
        db.flush()

        sub_a = GymSubscription(gym_id=gym_a.id, plan_id=free_plan.id, member_limit=30, coach_limit=5, status="active")
        sub_b = GymSubscription(gym_id=gym_b.id, plan_id=free_plan.id, member_limit=30, coach_limit=5, status="active")
        db.add_all([
            GymApplication(gym_id=gym_a.id, owner_id=owner_a.id, requested_plan_id=free_plan.id, legal_name="Alpha", business_email=owner_a.email, city="Colombo", status="verified"),
            sub_a,
            GymApplication(gym_id=gym_b.id, owner_id=owner_b.id, requested_plan_id=free_plan.id, legal_name="Beta", business_email=owner_b.email, city="Galle", status="verified"),
            sub_b,
        ])

        plan_a = MembershipPlan(gym_id=gym_a.id, name="Standard", price=Decimal("5000.00"), duration_days=30, is_active=True)
        plan_b = MembershipPlan(gym_id=gym_b.id, name="Beta Plan", price=Decimal("7500.00"), duration_days=30, is_active=True)
        db.add_all([plan_a, plan_b])
        db.flush()

        db.add_all([
            CoachProfile(user_id=coach_a1.id, specialty="Strength", bio="A1"),
            CoachProfile(user_id=coach_a2.id, specialty="Cardio", bio="A2"),
            CoachProfile(user_id=coach_b1.id, specialty="Mobility", bio="B1"),
            MemberProfile(
                user_id=member_a1.id, coach_id=coach_a1.id, membership_plan_id=plan_a.id,
                age=24, height_cm=170.0, weight_kg=65.0, target_weight_kg=62.0,
                fitness_goal="Toning", renewal_date=cur + timedelta(days=20),
            ),
            MemberProfile(
                user_id=member_a2.id, coach_id=coach_a2.id, membership_plan_id=plan_a.id,
                age=32, height_cm=180.0, weight_kg=90.0, target_weight_kg=82.0,
                fitness_goal="Fat loss", renewal_date=cur - timedelta(days=3),
            ),
            MemberProfile(
                user_id=member_b1.id, coach_id=coach_b1.id, membership_plan_id=plan_b.id,
                age=28, height_cm=175.0, weight_kg=75.0, target_weight_kg=72.0,
                fitness_goal="Strength", renewal_date=cur + timedelta(days=15),
            ),
        ])
        db.commit()

        headers = {
            "admin": {"Authorization": "Bearer " + create_token(admin)},
            "owner_a": {"Authorization": "Bearer " + create_token(owner_a)},
            "coach_a1": {"Authorization": "Bearer " + create_token(coach_a1)},
            "coach_a2": {"Authorization": "Bearer " + create_token(coach_a2)},
            "member_a1": {"Authorization": "Bearer " + create_token(member_a1)},
            "member_a2": {"Authorization": "Bearer " + create_token(member_a2)},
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
            "member_a2": member_a2.id,
            "member_b1": member_b1.id,
            "sub_a": sub_a.id,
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


def test_tc_be06_01_member_check_in_idempotent_daily(dash_env):
    client, SessionLocal, ids, headers = dash_env
    cur = today()

    first = client.post("/api/v1/attendance/check-in", headers=headers["member_a1"])
    assert first.status_code == 200
    b1 = first.json()
    assert b1["member_id"] == ids["member_a1"]
    assert b1["member_name"] == "Amaya Silva"
    assert b1["visit_date"] == cur.isoformat()
    assert b1["member_avatar_seed"]

    second = client.post("/api/v1/attendance/check-in", headers=headers["member_a1"])
    assert second.status_code == 200
    assert second.json()["id"] == b1["id"]

    with SessionLocal() as db:
        assert db.query(Attendance).filter_by(member_id=ids["member_a1"], visit_date=cur).count() == 1


def test_tc_be06_02_check_in_rbac_and_inactive_member(dash_env):
    client, SessionLocal, ids, headers = dash_env

    assert client.post("/api/v1/attendance/check-in", headers=headers["owner_a"]).status_code == 403
    assert client.post("/api/v1/attendance/check-in", headers=headers["coach_a1"]).status_code == 403

    with SessionLocal() as db:
        m = db.get(User, ids["member_a1"])
        m.is_active = False
        db.commit()

    assert client.post("/api/v1/attendance/check-in", headers=headers["member_a1"]).status_code == 401


def test_tc_be06_03_attendance_history_role_scoping(dash_env):
    client, _sl, ids, headers = dash_env

    client.post("/api/v1/attendance/check-in", headers=headers["member_a1"])
    client.post("/api/v1/attendance/check-in", headers=headers["member_a2"])
    client.post("/api/v1/attendance/check-in", headers=headers["member_b1"])

    owner_hist = client.get("/api/v1/attendance", headers=headers["owner_a"]).json()
    assert owner_hist["total"] == 2
    assert {r["member_id"] for r in owner_hist["items"]} == {ids["member_a1"], ids["member_a2"]}

    coach_hist = client.get("/api/v1/attendance", headers=headers["coach_a1"]).json()
    assert coach_hist["total"] == 1
    assert [r["member_id"] for r in coach_hist["items"]] == [ids["member_a1"]]

    member_hist = client.get("/api/v1/attendance", headers=headers["member_a1"]).json()
    assert member_hist["total"] == 1
    assert [r["member_id"] for r in member_hist["items"]] == [ids["member_a1"]]


def test_tc_be06_04_attendance_filters_and_invalid_member_guard(dash_env):
    client, SessionLocal, ids, headers = dash_env
    cur = today()
    past = cur - timedelta(days=3)

    with SessionLocal() as db:
        db.add_all([
            Attendance(member_id=ids["member_a1"], gym_id=ids["gym_a"], visit_date=past),
            Attendance(member_id=ids["member_a1"], gym_id=ids["gym_a"], visit_date=cur),
            Attendance(member_id=ids["member_a2"], gym_id=ids["gym_a"], visit_date=cur),
        ])
        db.commit()

    by_date = client.get(f"/api/v1/attendance?visit_date={past.isoformat()}", headers=headers["owner_a"]).json()
    assert by_date["total"] == 1 and by_date["items"][0]["visit_date"] == past.isoformat()

    by_search = client.get("/api/v1/attendance?search=Dinesh", headers=headers["owner_a"]).json()
    assert by_search["total"] == 1 and by_search["items"][0]["member_id"] == ids["member_a2"]

    by_member_page = client.get(f"/api/v1/attendance?member_id={ids['member_a1']}&limit=1&offset=0", headers=headers["owner_a"]).json()
    assert by_member_page["total"] == 2 and len(by_member_page["items"]) == 1
    assert by_member_page["items"][0]["visit_date"] == cur.isoformat()

    bad_range = client.get(f"/api/v1/attendance?from_date={cur.isoformat()}&to_date={past.isoformat()}", headers=headers["owner_a"])
    assert bad_range.status_code == 422

    assert client.get(f"/api/v1/attendance?member_id={ids['member_b1']}", headers=headers["owner_a"]).status_code == 404
    assert client.get(f"/api/v1/attendance?member_id={ids['member_a2']}", headers=headers["coach_a1"]).status_code == 404


def test_tc_be06_05_dashboard_alias_parity_and_admin_blocked(dash_env):
    client, _sl, _ids, headers = dash_env

    assert client.get("/api/v1/dashboard", headers=headers["admin"]).status_code == 403
    assert client.get("/api/v1/dashboard/summary", headers=headers["admin"]).status_code == 403

    for role in ("owner_a", "coach_a1", "member_a1"):
        d1 = client.get("/api/v1/dashboard", headers=headers[role])
        d2 = client.get("/api/v1/dashboard/summary", headers=headers[role])
        assert d1.status_code == 200 and d2.status_code == 200
        assert d1.json() == d2.json()


def test_tc_be06_06_owner_dashboard_metrics_and_cross_gym_isolation(dash_env):
    client, SessionLocal, ids, headers = dash_env
    cur = today()

    with SessionLocal() as db:
        db.add_all([
            Payment(
                gym_id=ids["gym_a"], member_id=ids["member_a1"], recorded_by=ids["owner_a"],
                amount=Decimal("5000.00"), paid_on=cur, period_start=cur, period_end=cur + timedelta(days=29), method="Cash",
            ),
            Payment(
                gym_id=ids["gym_b"], member_id=ids["member_b1"], recorded_by=ids["owner_a"],
                amount=Decimal("7500.00"), paid_on=cur, period_start=cur, period_end=cur + timedelta(days=29), method="Card",
            ),
            Attendance(member_id=ids["member_a1"], gym_id=ids["gym_a"], visit_date=cur),
            Attendance(member_id=ids["member_b1"], gym_id=ids["gym_b"], visit_date=cur),
        ])
        db.commit()

    m = client.get("/api/v1/dashboard", headers=headers["owner_a"]).json()["metrics"]
    assert m["total_members"] == 2
    assert m["active_members"] == 2
    assert m["paid_members"] == 1
    assert m["unpaid_members"] == 1
    assert m["expired_members"] == 1
    assert m["today_visits"] == 1
    assert m["monthly_revenue"] == 5000.0


def test_tc_be06_07_owner_dashboard_charts_and_recent_lists(dash_env):
    client, SessionLocal, ids, headers = dash_env
    cur = today()

    with SessionLocal() as db:
        db.add(
            Payment(
                gym_id=ids["gym_a"], member_id=ids["member_a1"], recorded_by=ids["owner_a"],
                amount=Decimal("5000.00"), paid_on=cur, period_start=cur, period_end=cur + timedelta(days=29), method="Card", reference="REF-1",
            )
        )
        db.commit()

    body = client.get("/api/v1/dashboard", headers=headers["owner_a"]).json()
    assert len(body["revenue_history"]) == 6
    assert body["revenue_history"][-1]["value"] == 5000.0
    assert len(body["recent_payments"]) == 1
    assert body["recent_payments"][0]["receipt_number"].startswith("SX-")
    assert len(body["recent_members"]) == 2
    assert body["weekly_attendance"] == []
    assert body["upcoming_workouts"] == []


def test_tc_be06_08_coach_dashboard_roster_metrics(dash_env):
    client, SessionLocal, ids, headers = dash_env
    cur = today()

    with SessionLocal() as db:
        wp1 = WorkoutPlan(
            gym_id=ids["gym_a"], coach_id=ids["coach_a1"], member_id=ids["member_a1"],
            title="Upper Push", category="Push", scheduled_date=cur, duration_minutes=45,
        )
        wp2 = WorkoutPlan(
            gym_id=ids["gym_a"], coach_id=ids["coach_a2"], member_id=ids["member_a2"],
            title="Other Coach Plan", category="Legs", scheduled_date=cur, duration_minutes=45,
        )
        db.add_all([wp1, wp2])
        db.flush()
        db.add_all([
            WorkoutSession(workout_plan_id=wp1.id, member_id=ids["member_a1"], session_date=cur, completed_at=now()),
            ScheduleRequest(member_id=ids["member_a1"], coach_id=ids["coach_a1"], gym_id=ids["gym_a"], goal="Hypertrophy", days_per_week=4, status="pending"),
            ScheduleRequest(member_id=ids["member_a2"], coach_id=ids["coach_a2"], gym_id=ids["gym_a"], goal="Other", days_per_week=3, status="pending"),
            Payment(
                gym_id=ids["gym_a"], member_id=ids["member_a1"], recorded_by=ids["owner_a"],
                amount=Decimal("5000.00"), paid_on=cur, period_start=cur, period_end=cur + timedelta(days=29), method="Cash",
            ),
        ])
        db.commit()

    m = client.get("/api/v1/dashboard", headers=headers["coach_a1"]).json()["metrics"]
    assert m["active_members"] == 1
    assert m["paid_members"] == 1
    assert m["unpaid_members"] == 0
    assert m["completed_workouts"] == 1
    assert m["consistency"] == 100
    assert m["pending_requests"] == 1


def test_tc_be06_09_coach_dashboard_weekly_attendance_and_no_revenue_leak(dash_env):
    client, SessionLocal, ids, headers = dash_env
    cur = today()

    with SessionLocal() as db:
        db.add_all([
            Attendance(member_id=ids["member_a1"], gym_id=ids["gym_a"], visit_date=cur),
            Attendance(member_id=ids["member_a2"], gym_id=ids["gym_a"], visit_date=cur),
            WorkoutPlan(
                gym_id=ids["gym_a"], coach_id=ids["coach_a1"], member_id=ids["member_a1"],
                title="Upcoming Pull", category="Pull", scheduled_date=cur + timedelta(days=1), duration_minutes=50,
            ),
        ])
        db.commit()

    body = client.get("/api/v1/dashboard", headers=headers["coach_a1"]).json()
    assert len(body["weekly_attendance"]) == 7
    assert body["weekly_attendance"][-1]["value"] == 1.0
    assert [u["title"] for u in body["upcoming_workouts"]] == ["Upcoming Pull"]
    assert len(body["recent_members"]) == 1
    assert body["revenue_history"] == []
    assert body["recent_payments"] == []


def test_tc_be06_10_member_dashboard_profile_checkin_and_upcoming(dash_env):
    client, SessionLocal, ids, headers = dash_env
    cur = today()

    with SessionLocal() as db:
        db.add(
            WorkoutPlan(
                gym_id=ids["gym_a"], coach_id=ids["coach_a1"], member_id=ids["member_a1"],
                title="Today Full Body", category="Full body", scheduled_date=cur, duration_minutes=45,
            )
        )
        db.commit()

    before = client.get("/api/v1/dashboard", headers=headers["member_a1"]).json()
    assert before["member_profile"]["id"] == ids["member_a1"]
    assert before["member_profile"]["bmi"] == 22.5
    assert before["metrics"]["checked_in"] == 0
    assert before["metrics"]["monthly_visits"] == 0
    assert len(before["weekly_attendance"]) == 7
    assert [u["title"] for u in before["upcoming_workouts"]] == ["Today Full Body"]

    client.post("/api/v1/attendance/check-in", headers=headers["member_a1"])
    after = client.get("/api/v1/dashboard", headers=headers["member_a1"]).json()
    assert after["metrics"]["checked_in"] == 1
    assert after["metrics"]["monthly_visits"] == 1
    assert after["weekly_attendance"][-1]["value"] == 1.0


def test_tc_be06_11_member_dashboard_streak_and_consistency(dash_env):
    client, SessionLocal, ids, headers = dash_env
    cur = today()

    with SessionLocal() as db:
        for offset in (0, 1, 3):
            d = cur - timedelta(days=offset)
            wp = WorkoutPlan(
                gym_id=ids["gym_a"], coach_id=ids["coach_a1"], member_id=ids["member_a1"],
                title=f"Day-{offset}", category="Full body", scheduled_date=d, duration_minutes=40,
            )
            db.add(wp)
            db.flush()
            db.add(WorkoutSession(workout_plan_id=wp.id, member_id=ids["member_a1"], session_date=d, completed_at=now()))
        db.add(
            WorkoutPlan(
                gym_id=ids["gym_a"], coach_id=ids["coach_a1"], member_id=ids["member_a1"],
                title="Missed", category="Core", scheduled_date=cur - timedelta(days=2), duration_minutes=30,
            )
        )
        db.commit()

    m = client.get("/api/v1/dashboard", headers=headers["member_a1"]).json()["metrics"]
    assert m["streak"] == 2
    assert m["consistency"] == 75


def test_tc_be06_12_suspended_subscription_blocks_attendance_and_dashboard(dash_env):
    client, SessionLocal, ids, headers = dash_env

    with SessionLocal() as db:
        sub = db.get(GymSubscription, ids["sub_a"])
        sub.status = "suspended"
        db.commit()

    for call in (
        lambda: client.post("/api/v1/attendance/check-in", headers=headers["member_a1"]),
        lambda: client.get("/api/v1/attendance", headers=headers["owner_a"]),
        lambda: client.get("/api/v1/dashboard", headers=headers["owner_a"]),
    ):
        res = call()
        assert res.status_code == 403
        assert res.json()["detail"]["code"] == "subscription_required"
