"""Backend QA Doc 04 — Coach & Member Roster Management (SPOT-340).

Covers all endpoints in:
  - backend/routers/CoachRouter.py  (/api/v1/coaches*)
  - backend/routers/MemberRouter.py (/api/v1/members*)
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
    Notification,
    PlatformPlan,
    ScheduleRequest,
    User,
)
from backend.security import create_token, hash_password
from backend.time import today


@pytest.fixture()
def roster_env():
    """Isolated SQLite DB with two active gyms, plans, coaches, and members."""
    tmpdir = tempfile.TemporaryDirectory()
    db_path = os.path.join(tmpdir.name, "doc04_roster.sqlite")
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
    pw_hash = hash_password("RosterPass123")
    cur = today()

    with SessionLocal() as db:
        ensure_plans(db)
        free_plan = db.query(PlatformPlan).filter_by(slug="free").one()

        gym_a = Gym(name="Alpha Gym", address="Colombo 03", currency="LKR", member_limit=3)
        gym_b = Gym(name="Beta Gym", address="Kandy", currency="LKR", member_limit=10)
        db.add_all([gym_a, gym_b])
        db.flush()

        owner_a = User(name="Owner Alpha", email="owner_a@doc04.com", role="owner", gym_id=gym_a.id, password_hash=pw_hash)
        coach_a1 = User(name="Coach Alpha One", email="coach_a1@doc04.com", role="coach", gym_id=gym_a.id, phone="0771111111", password_hash=pw_hash)
        member_a1 = User(name="Member Alpha One", email="member_a1@doc04.com", role="member", gym_id=gym_a.id, phone="0772222222", password_hash=pw_hash)

        owner_b = User(name="Owner Beta", email="owner_b@doc04.com", role="owner", gym_id=gym_b.id, password_hash=pw_hash)
        coach_b1 = User(name="Coach Beta One", email="coach_b1@doc04.com", role="coach", gym_id=gym_b.id, phone="0773333333", password_hash=pw_hash)
        member_b1 = User(name="Member Beta One", email="member_b1@doc04.com", role="member", gym_id=gym_b.id, phone="0774444444", password_hash=pw_hash)

        db.add_all([owner_a, coach_a1, member_a1, owner_b, coach_b1, member_b1])
        db.flush()

        db.add_all([
            GymApplication(
                gym_id=gym_a.id, owner_id=owner_a.id, requested_plan_id=free_plan.id,
                legal_name="Alpha Gym Ltd", business_email=owner_a.email, city="Colombo", status="verified",
            ),
            GymSubscription(
                gym_id=gym_a.id, plan_id=free_plan.id,
                member_limit=3, coach_limit=2, status="active",
            ),
            GymApplication(
                gym_id=gym_b.id, owner_id=owner_b.id, requested_plan_id=free_plan.id,
                legal_name="Beta Gym Ltd", business_email=owner_b.email, city="Kandy", status="verified",
            ),
            GymSubscription(
                gym_id=gym_b.id, plan_id=free_plan.id,
                member_limit=10, coach_limit=5, status="active",
            ),
        ])

        plan_active = MembershipPlan(gym_id=gym_a.id, name="Monthly Pro", price=5000, duration_days=30, is_active=True)
        plan_retired = MembershipPlan(gym_id=gym_a.id, name="Legacy Plan", price=3000, duration_days=30, is_active=False)
        plan_b = MembershipPlan(gym_id=gym_b.id, name="Beta Standard", price=4500, duration_days=30, is_active=True)
        db.add_all([plan_active, plan_retired, plan_b])
        db.flush()

        db.add_all([
            CoachProfile(user_id=coach_a1.id, specialty="Strength & Conditioning", bio="Lead strength coach"),
            CoachProfile(user_id=coach_b1.id, specialty="Mobility", bio="Beta branch coach"),
            MemberProfile(
                user_id=member_a1.id, coach_id=coach_a1.id, membership_plan_id=plan_active.id,
                age=26, height_cm=175.0, weight_kg=75.0, target_weight_kg=72.0,
                fitness_goal="Lean mass", renewal_date=cur + timedelta(days=20),
            ),
            MemberProfile(
                user_id=member_b1.id, coach_id=coach_b1.id, membership_plan_id=plan_b.id,
                age=29, height_cm=168.0, weight_kg=64.0, target_weight_kg=60.0,
                fitness_goal="Endurance", renewal_date=cur + timedelta(days=20),
            ),
            FitnessProgress(member_id=member_a1.id, recorded_on=cur, weight_kg=75.0, height_cm=175.0, notes="Initial"),
        ])
        db.commit()

        headers = {
            "owner_a": {"Authorization": "Bearer " + create_token(owner_a)},
            "coach_a1": {"Authorization": "Bearer " + create_token(coach_a1)},
            "member_a1": {"Authorization": "Bearer " + create_token(member_a1)},
            "owner_b": {"Authorization": "Bearer " + create_token(owner_b)},
            "coach_b1": {"Authorization": "Bearer " + create_token(coach_b1)},
            "member_b1": {"Authorization": "Bearer " + create_token(member_b1)},
        }
        ids = {
            "gym_a": gym_a.id,
            "gym_b": gym_b.id,
            "owner_a": owner_a.id,
            "coach_a1": coach_a1.id,
            "member_a1": member_a1.id,
            "coach_b1": coach_b1.id,
            "member_b1": member_b1.id,
            "plan_active": plan_active.id,
            "plan_retired": plan_retired.id,
            "plan_b": plan_b.id,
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


def _coach_payload(email: str, name="Coach Alpha Two", specialty="Hypertrophy"):
    return {
        "name": name,
        "phone": "0778889999",
        "specialty": specialty,
        "bio": "Certified coach",
        "email": email,
        "password": "CoachSecure123",
    }


def _member_payload(email: str, coach_id: int, plan_id: int, name="New Member", renewal_days=30):
    return {
        "name": name,
        "phone": "0775556666",
        "age": 24,
        "height_cm": 180.0,
        "weight_kg": 81.0,
        "target_weight_kg": 76.0,
        "fitness_goal": "Fat loss",
        "coach_id": coach_id,
        "membership_plan_id": plan_id,
        "renewal_date": (today() + timedelta(days=renewal_days)).isoformat(),
        "email": email,
        "password": "MemberSecure123",
    }


def test_tc_be04_01_coach_crud_and_member_count(roster_env):
    client, _sl, ids, headers = roster_env

    listing = client.get("/api/v1/coaches", headers=headers["owner_a"])
    assert listing.status_code == 200
    body = listing.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == ids["coach_a1"]
    assert body["items"][0]["member_count"] == 1

    created = client.post(
        "/api/v1/coaches",
        headers=headers["owner_a"],
        json=_coach_payload("coach_a2@doc04.com"),
    )
    assert created.status_code == 201
    c2 = created.json()
    assert c2["role"] == "coach"
    assert c2["member_count"] == 0
    assert c2["specialty"] == "Hypertrophy"

    fetched = client.get(f"/api/v1/coaches/{c2['id']}", headers=headers["owner_a"])
    assert fetched.status_code == 200
    assert fetched.json()["email"] == "coach_a2@doc04.com"

    updated = client.patch(
        f"/api/v1/coaches/{c2['id']}",
        headers=headers["owner_a"],
        json={
            "name": "Coach Alpha Two Updated",
            "phone": "0770001111",
            "specialty": "Olympic Weightlifting",
            "bio": "Updated bio",
            "is_active": True,
        },
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Coach Alpha Two Updated"
    assert updated.json()["specialty"] == "Olympic Weightlifting"


def test_tc_be04_02_coach_duplicate_email_and_limit_enforcement(roster_env):
    client, _sl, _ids, headers = roster_env

    dup = client.post(
        "/api/v1/coaches",
        headers=headers["owner_a"],
        json=_coach_payload("coach_a1@doc04.com"),
    )
    assert dup.status_code == 409

    ok = client.post(
        "/api/v1/coaches",
        headers=headers["owner_a"],
        json=_coach_payload("coach_a2@doc04.com"),
    )
    assert ok.status_code == 201

    over_limit = client.post(
        "/api/v1/coaches",
        headers=headers["owner_a"],
        json=_coach_payload("coach_a3@doc04.com"),
    )
    assert over_limit.status_code == 409
    assert "coach limit" in over_limit.json()["detail"].lower()


def test_tc_be04_03_coach_deactivation_guard_and_reactivation_limit(roster_env):
    client, _sl, ids, headers = roster_env

    blocked = client.patch(
        f"/api/v1/coaches/{ids['coach_a1']}",
        headers=headers["owner_a"],
        json={
            "name": "Coach Alpha One",
            "phone": "0771111111",
            "specialty": "Strength",
            "bio": "Lead",
            "is_active": False,
        },
    )
    assert blocked.status_code == 409
    assert "reassign" in blocked.json()["detail"].lower()

    coach_a2_id = client.post(
        "/api/v1/coaches",
        headers=headers["owner_a"],
        json=_coach_payload("coach_a2@doc04.com"),
    ).json()["id"]

    reassigned = client.patch(
        f"/api/v1/members/{ids['member_a1']}",
        headers=headers["owner_a"],
        json={
            "name": "Member Alpha One",
            "phone": "0772222222",
            "age": 26,
            "height_cm": 175.0,
            "weight_kg": 75.0,
            "target_weight_kg": 72.0,
            "fitness_goal": "Lean mass",
            "coach_id": coach_a2_id,
            "membership_plan_id": ids["plan_active"],
            "renewal_date": (today() + timedelta(days=20)).isoformat(),
            "is_active": True,
        },
    )
    assert reassigned.status_code == 200

    deactivated = client.patch(
        f"/api/v1/coaches/{ids['coach_a1']}",
        headers=headers["owner_a"],
        json={
            "name": "Coach Alpha One",
            "phone": "0771111111",
            "specialty": "Strength",
            "bio": "Lead",
            "is_active": False,
        },
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["is_active"] is False

    assert client.get("/api/v1/coaches/me/members", headers=headers["coach_a1"]).status_code == 401

    coach_a3 = client.post(
        "/api/v1/coaches",
        headers=headers["owner_a"],
        json=_coach_payload("coach_a3@doc04.com", name="Coach Alpha Three"),
    )
    assert coach_a3.status_code == 201

    reactivate = client.patch(
        f"/api/v1/coaches/{ids['coach_a1']}",
        headers=headers["owner_a"],
        json={
            "name": "Coach Alpha One",
            "phone": "0771111111",
            "specialty": "Strength",
            "bio": "Lead",
            "is_active": True,
        },
    )
    assert reactivate.status_code == 409
    assert "coach limit" in reactivate.json()["detail"].lower()


def test_tc_be04_04_coach_endpoints_rbac_and_cross_gym_isolation(roster_env):
    client, _sl, ids, headers = roster_env

    for role in ("coach_a1", "member_a1"):
        assert client.get("/api/v1/coaches", headers=headers[role]).status_code == 403
        assert client.post("/api/v1/coaches", headers=headers[role], json=_coach_payload(f"x_{role}@doc04.com")).status_code == 403
        assert client.get(f"/api/v1/coaches/{ids['coach_a1']}", headers=headers[role]).status_code == 403
        assert client.patch(
            f"/api/v1/coaches/{ids['coach_a1']}",
            headers=headers[role],
            json={"name": "Nope", "phone": "", "specialty": "None", "bio": "", "is_active": True},
        ).status_code == 403

    assert client.get(f"/api/v1/coaches/{ids['coach_b1']}", headers=headers["owner_a"]).status_code == 404
    assert client.patch(
        f"/api/v1/coaches/{ids['coach_b1']}",
        headers=headers["owner_a"],
        json={"name": "Cross Gym", "phone": "", "specialty": "None", "bio": "", "is_active": True},
    ).status_code == 404


def test_tc_be04_05_coach_me_members_roster_and_rbac(roster_env):
    client, _sl, ids, headers = roster_env

    for role in ("owner_a", "member_a1"):
        assert client.get("/api/v1/coaches/me/members", headers=headers[role]).status_code == 403

    coach_a2_id = client.post(
        "/api/v1/coaches",
        headers=headers["owner_a"],
        json=_coach_payload("coach_a2@doc04.com"),
    ).json()["id"]

    m2 = client.post(
        "/api/v1/members",
        headers=headers["owner_a"],
        json=_member_payload("m_other_coach@doc04.com", coach_a2_id, ids["plan_active"], name="Other Roster Member"),
    )
    assert m2.status_code == 201

    my_roster = client.get("/api/v1/coaches/me/members", headers=headers["coach_a1"])
    assert my_roster.status_code == 200
    assert [m["id"] for m in my_roster.json()["items"]] == [ids["member_a1"]]

    searched = client.get("/api/v1/coaches/me/members?search=Alpha&status=review", headers=headers["coach_a1"])
    assert searched.status_code == 200
    assert searched.json()["total"] == 1


def test_tc_be04_06_owner_create_member_side_effects(roster_env):
    client, SessionLocal, ids, headers = roster_env

    res = client.post(
        "/api/v1/members",
        headers=headers["owner_a"],
        json=_member_payload("created_member@doc04.com", ids["coach_a1"], ids["plan_active"], name="Sahan Perera"),
    )
    assert res.status_code == 201
    data = res.json()
    assert data["coach_name"] == "Coach Alpha One"
    assert data["plan_name"] == "Monthly Pro"
    assert data["bmi"] == 25.0
    assert data["membership_status"] == "active"
    assert data["payment_status"] == "unpaid"

    with SessionLocal() as db:
        fp = db.query(FitnessProgress).filter_by(member_id=data["id"]).one()
        assert fp.notes == "Starting measurement"
        assert fp.weight_kg == 81.0

        member_notifs = db.query(Notification).filter_by(user_id=data["id"]).all()
        coach_notifs = db.query(Notification).filter_by(user_id=ids["coach_a1"]).all()
        assert any("Welcome to SpotterX!" in n.title for n in member_notifs)
        assert any("Sahan Perera" in n.message for n in coach_notifs)


def test_tc_be04_07_coach_create_member_self_roster_only(roster_env):
    client, _sl, ids, headers = roster_env

    coach_a2_id = client.post(
        "/api/v1/coaches",
        headers=headers["owner_a"],
        json=_coach_payload("coach_a2@doc04.com"),
    ).json()["id"]

    own_ok = client.post(
        "/api/v1/members",
        headers=headers["coach_a1"],
        json=_member_payload("coach_created@doc04.com", ids["coach_a1"], ids["plan_active"], name="Coach Own Member"),
    )
    assert own_ok.status_code == 201

    other_forbidden = client.post(
        "/api/v1/members",
        headers=headers["coach_a1"],
        json=_member_payload("wrong_coach@doc04.com", coach_a2_id, ids["plan_active"]),
    )
    assert other_forbidden.status_code == 403
    assert "own roster" in other_forbidden.json()["detail"].lower()

    member_forbidden = client.post(
        "/api/v1/members",
        headers=headers["member_a1"],
        json=_member_payload("by_member@doc04.com", ids["coach_a1"], ids["plan_active"]),
    )
    assert member_forbidden.status_code == 403


def test_tc_be04_08_member_capacity_limit_on_create_and_reactivate(roster_env):
    client, _sl, ids, headers = roster_env

    m2 = client.post(
        "/api/v1/members",
        headers=headers["owner_a"],
        json=_member_payload("cap2@doc04.com", ids["coach_a1"], ids["plan_active"], name="Cap Two"),
    )
    m3 = client.post(
        "/api/v1/members",
        headers=headers["owner_a"],
        json=_member_payload("cap3@doc04.com", ids["coach_a1"], ids["plan_active"], name="Cap Three"),
    )
    assert m2.status_code == 201 and m3.status_code == 201

    m4_blocked = client.post(
        "/api/v1/members",
        headers=headers["owner_a"],
        json=_member_payload("cap4@doc04.com", ids["coach_a1"], ids["plan_active"], name="Cap Four"),
    )
    assert m4_blocked.status_code == 409
    assert "upgrade your platform plan" in m4_blocked.json()["detail"].lower()

    m2_id = m2.json()["id"]
    deact = client.patch(
        f"/api/v1/members/{m2_id}",
        headers=headers["owner_a"],
        json={
            "name": "Cap Two",
            "phone": "0775556666",
            "age": 24,
            "height_cm": 180.0,
            "weight_kg": 81.0,
            "target_weight_kg": 76.0,
            "fitness_goal": "Fat loss",
            "coach_id": ids["coach_a1"],
            "membership_plan_id": ids["plan_active"],
            "renewal_date": (today() + timedelta(days=30)).isoformat(),
            "is_active": False,
        },
    )
    assert deact.status_code == 200

    m4_ok = client.post(
        "/api/v1/members",
        headers=headers["owner_a"],
        json=_member_payload("cap4@doc04.com", ids["coach_a1"], ids["plan_active"], name="Cap Four"),
    )
    assert m4_ok.status_code == 201

    react_blocked = client.patch(
        f"/api/v1/members/{m2_id}",
        headers=headers["owner_a"],
        json={
            "name": "Cap Two",
            "phone": "0775556666",
            "age": 24,
            "height_cm": 180.0,
            "weight_kg": 81.0,
            "target_weight_kg": 76.0,
            "fitness_goal": "Fat loss",
            "coach_id": ids["coach_a1"],
            "membership_plan_id": ids["plan_active"],
            "renewal_date": (today() + timedelta(days=30)).isoformat(),
            "is_active": True,
        },
    )
    assert react_blocked.status_code == 409


def test_tc_be04_09_member_assignment_validation_coach_and_plan(roster_env):
    client, _sl, ids, headers = roster_env

    inactive_coach_id = client.post(
        "/api/v1/coaches",
        headers=headers["owner_a"],
        json=_coach_payload("inactive_c@doc04.com", name="Inactive Coach"),
    ).json()["id"]
    client.patch(
        f"/api/v1/coaches/{inactive_coach_id}",
        headers=headers["owner_a"],
        json={"name": "Inactive Coach", "phone": "", "specialty": "General", "bio": "", "is_active": False},
    )

    bad_combos = [
        ("inactive_coach@doc04.com", inactive_coach_id, ids["plan_active"]),
        ("foreign_coach@doc04.com", ids["coach_b1"], ids["plan_active"]),
        ("retired_plan@doc04.com", ids["coach_a1"], ids["plan_retired"]),
        ("foreign_plan@doc04.com", ids["coach_a1"], ids["plan_b"]),
    ]
    for email, cid, pid in bad_combos:
        res = client.post(
            "/api/v1/members",
            headers=headers["owner_a"],
            json=_member_payload(email, cid, pid),
        )
        assert res.status_code == 422


def test_tc_be04_10_member_directory_scoping_filters_and_date_validation(roster_env):
    client, _sl, ids, headers = roster_env

    assert client.get("/api/v1/members", headers=headers["member_a1"]).status_code == 403

    coach_a2_id = client.post(
        "/api/v1/coaches",
        headers=headers["owner_a"],
        json=_coach_payload("coach_a2@doc04.com"),
    ).json()["id"]

    m_inact = client.post(
        "/api/v1/members",
        headers=headers["owner_a"],
        json=_member_payload("inactive_m@doc04.com", coach_a2_id, ids["plan_active"], name="Zebra Inactive"),
    ).json()
    client.patch(
        f"/api/v1/members/{m_inact['id']}",
        headers=headers["owner_a"],
        json={
            "name": "Zebra Inactive",
            "phone": "0775556666",
            "age": 24,
            "height_cm": 180.0,
            "weight_kg": 81.0,
            "target_weight_kg": 76.0,
            "fitness_goal": "Fat loss",
            "coach_id": coach_a2_id,
            "membership_plan_id": ids["plan_active"],
            "renewal_date": (today() + timedelta(days=30)).isoformat(),
            "is_active": False,
        },
    )

    owner_all = client.get("/api/v1/members?status=all", headers=headers["owner_a"]).json()
    assert owner_all["total"] == 2
    assert {m["id"] for m in owner_all["items"]} == {ids["member_a1"], m_inact["id"]}

    owner_inactive = client.get("/api/v1/members?status=inactive&search=Zebra", headers=headers["owner_a"]).json()
    assert owner_inactive["total"] == 1
    assert owner_inactive["items"][0]["id"] == m_inact["id"]

    coach_view = client.get("/api/v1/members", headers=headers["coach_a1"]).json()
    assert coach_view["total"] == 1
    assert coach_view["items"][0]["id"] == ids["member_a1"]

    today_str = today().isoformat()
    date_ok = client.get(f"/api/v1/members?from_date={today_str}&to_date={today_str}", headers=headers["owner_a"])
    assert date_ok.status_code == 200 and date_ok.json()["total"] == 2

    future_start = (today() + timedelta(days=5)).isoformat()
    bad_range = client.get(f"/api/v1/members?from_date={future_start}&to_date={today_str}", headers=headers["owner_a"])
    assert bad_range.status_code == 422


def test_tc_be04_11_member_selector_and_membership_options(roster_env):
    client, _sl, ids, headers = roster_env

    assert client.get("/api/v1/members/options", headers=headers["member_a1"]).status_code == 403
    assert client.get("/api/v1/members/membership-options", headers=headers["member_a1"]).status_code == 403

    for role in ("owner_a", "coach_a1"):
        opts = client.get("/api/v1/members/options", headers=headers[role])
        assert opts.status_code == 200
        items = opts.json()["items"]
        assert len(items) == 1
        assert items[0]["id"] == ids["member_a1"]
        assert items[0]["plan_name"] == "Monthly Pro"
        assert "last_period_end" in items[0]

        plans = client.get("/api/v1/members/membership-options", headers=headers[role])
        assert plans.status_code == 200
        plan_ids = {p["id"] for p in plans.json()}
        assert ids["plan_active"] in plan_ids
        assert ids["plan_b"] not in plan_ids


def test_tc_be04_12_member_self_profile_endpoint(roster_env):
    client, _sl, ids, headers = roster_env

    assert client.get("/api/v1/members/me", headers=headers["owner_a"]).status_code == 403
    assert client.get("/api/v1/members/me", headers=headers["coach_a1"]).status_code == 403

    me = client.get("/api/v1/members/me", headers=headers["member_a1"])
    assert me.status_code == 200
    body = me.json()
    assert body["id"] == ids["member_a1"]
    assert body["email"] == "member_a1@doc04.com"
    assert body["bmi"] == 24.5


def test_tc_be04_13_member_detail_accessible_member_isolation(roster_env):
    client, _sl, ids, headers = roster_env

    assert client.get(f"/api/v1/members/{ids['member_a1']}", headers=headers["owner_a"]).status_code == 200
    assert client.get(f"/api/v1/members/{ids['member_a1']}", headers=headers["coach_a1"]).status_code == 200
    assert client.get(f"/api/v1/members/{ids['member_a1']}", headers=headers["member_a1"]).status_code == 200

    assert client.get(f"/api/v1/members/{ids['member_b1']}", headers=headers["owner_a"]).status_code == 404
    assert client.get(f"/api/v1/members/{ids['member_b1']}", headers=headers["coach_a1"]).status_code == 404
    assert client.get(f"/api/v1/members/{ids['member_b1']}", headers=headers["member_a1"]).status_code == 404

    coach_a2_id = client.post(
        "/api/v1/coaches",
        headers=headers["owner_a"],
        json=_coach_payload("coach_a2@doc04.com"),
    ).json()["id"]
    m_other = client.post(
        "/api/v1/members",
        headers=headers["owner_a"],
        json=_member_payload("m_c2@doc04.com", coach_a2_id, ids["plan_active"], name="Coach Two Member"),
    ).json()["id"]

    assert client.get(f"/api/v1/members/{m_other}", headers=headers["coach_a1"]).status_code == 404
    assert client.get(f"/api/v1/members/{m_other}", headers=headers["member_a1"]).status_code == 404


def test_tc_be04_14_member_update_measurement_sync_and_coach_reassignment(roster_env):
    client, SessionLocal, ids, headers = roster_env

    coach_a2_id = client.post(
        "/api/v1/coaches",
        headers=headers["owner_a"],
        json=_coach_payload("coach_a2@doc04.com"),
    ).json()["id"]

    with SessionLocal() as db:
        req = ScheduleRequest(
            member_id=ids["member_a1"],
            coach_id=ids["coach_a1"],
            gym_id=ids["gym_a"],
            goal="Strength cycle",
            days_per_week=4,
            status="pending",
        )
        db.add(req)
        db.commit()
        req_id = req.id

    patch_payload = {
        "name": "Member Alpha Updated",
        "phone": "0779990000",
        "age": 27,
        "height_cm": 175.0,
        "weight_kg": 80.0,
        "target_weight_kg": 74.0,
        "fitness_goal": "Strength gain",
        "coach_id": coach_a2_id,
        "membership_plan_id": ids["plan_active"],
        "renewal_date": (today() + timedelta(days=25)).isoformat(),
        "is_active": True,
    }

    assert client.patch(f"/api/v1/members/{ids['member_a1']}", headers=headers["coach_a1"], json=patch_payload).status_code == 403
    assert client.patch(f"/api/v1/members/{ids['member_a1']}", headers=headers["member_a1"], json=patch_payload).status_code == 403

    updated = client.patch(f"/api/v1/members/{ids['member_a1']}", headers=headers["owner_a"], json=patch_payload)
    assert updated.status_code == 200
    body = updated.json()
    assert body["coach_id"] == coach_a2_id
    assert body["coach_name"] == "Coach Alpha Two"
    assert body["bmi"] == 26.1

    with SessionLocal() as db:
        fp = db.query(FitnessProgress).filter_by(member_id=ids["member_a1"], recorded_on=today()).one()
        assert fp.weight_kg == 80.0
        migrated_req = db.get(ScheduleRequest, req_id)
        assert migrated_req.coach_id == coach_a2_id
        notif = db.query(Notification).filter_by(user_id=coach_a2_id, title="Member assigned").first()
        assert notif is not None


def test_tc_be04_15_member_update_retired_plan_retention_and_deactivation(roster_env):
    client, SessionLocal, ids, headers = roster_env

    with SessionLocal() as db:
        plan = db.get(MembershipPlan, ids["plan_active"])
        plan.is_active = False
        db.commit()

    keep_retired = client.patch(
        f"/api/v1/members/{ids['member_a1']}",
        headers=headers["owner_a"],
        json={
            "name": "Member Alpha One",
            "phone": "0772222222",
            "age": 26,
            "height_cm": 175.0,
            "weight_kg": 75.0,
            "target_weight_kg": 72.0,
            "fitness_goal": "Maintenance",
            "coach_id": ids["coach_a1"],
            "membership_plan_id": ids["plan_active"],
            "renewal_date": (today() + timedelta(days=20)).isoformat(),
            "is_active": True,
        },
    )
    assert keep_retired.status_code == 200
    assert keep_retired.json()["fitness_goal"] == "Maintenance"

    new_with_retired = client.post(
        "/api/v1/members",
        headers=headers["owner_a"],
        json=_member_payload("late_joiner@doc04.com", ids["coach_a1"], ids["plan_active"]),
    )
    assert new_with_retired.status_code == 422

    deactivated = client.patch(
        f"/api/v1/members/{ids['member_a1']}",
        headers=headers["owner_a"],
        json={
            "name": "Member Alpha One",
            "phone": "0772222222",
            "age": 26,
            "height_cm": 175.0,
            "weight_kg": 75.0,
            "target_weight_kg": 72.0,
            "fitness_goal": "Maintenance",
            "coach_id": ids["coach_a1"],
            "membership_plan_id": ids["plan_active"],
            "renewal_date": (today() + timedelta(days=20)).isoformat(),
            "is_active": False,
        },
    )
    assert deactivated.status_code == 200 and deactivated.json()["is_active"] is False
    assert client.get("/api/v1/members/me", headers=headers["member_a1"]).status_code == 401


def test_tc_be04_16_schema_validation_and_strict_fields(roster_env):
    client, _sl, ids, headers = roster_env

    bad_coach_pw = _coach_payload("weakpw@doc04.com")
    bad_coach_pw["password"] = "short"
    assert client.post("/api/v1/coaches", headers=headers["owner_a"], json=bad_coach_pw).status_code == 422

    extra_coach = _coach_payload("extra_c@doc04.com")
    extra_coach["unexpected_field"] = "forbidden"
    assert client.post("/api/v1/coaches", headers=headers["owner_a"], json=extra_coach).status_code == 422

    bad_age = _member_payload("age@doc04.com", ids["coach_a1"], ids["plan_active"])
    bad_age["age"] = 10
    assert client.post("/api/v1/members", headers=headers["owner_a"], json=bad_age).status_code == 422

    bad_metrics = _member_payload("metrics@doc04.com", ids["coach_a1"], ids["plan_active"])
    bad_metrics["height_cm"] = 50.0
    bad_metrics["weight_kg"] = 500.0
    assert client.post("/api/v1/members", headers=headers["owner_a"], json=bad_metrics).status_code == 422

    extra_member = _member_payload("extra_m@doc04.com", ids["coach_a1"], ids["plan_active"])
    extra_member["role"] = "owner"
    assert client.post("/api/v1/members", headers=headers["owner_a"], json=extra_member).status_code == 422
