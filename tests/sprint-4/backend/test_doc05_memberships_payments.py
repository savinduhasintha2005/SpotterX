"""Backend QA Doc 05 — Membership Plans, Billing Payments & Atomic Renewals (SPOT-340).

Covers all endpoints in:
  - backend/routers/MembershipRouter.py (/api/v1/memberships*)
  - backend/routers/PaymentRouter.py    (/api/v1/payments*)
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
    CoachProfile,
    Gym,
    GymApplication,
    GymSubscription,
    MemberProfile,
    MembershipPlan,
    Payment,
    PlatformPlan,
    User,
)
from backend.security import create_token, hash_password
from backend.time import today


@pytest.fixture()
def billing_env():
    """Isolated SQLite DB with two active gyms, plans, coaches, and members."""
    tmpdir = tempfile.TemporaryDirectory()
    db_path = os.path.join(tmpdir.name, "doc05_billing.sqlite")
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
    pw_hash = hash_password("BillingPass123")
    cur = today()

    with SessionLocal() as db:
        ensure_plans(db)
        free_plan = db.query(PlatformPlan).filter_by(slug="free").one()

        gym_a = Gym(name="Alpha Gym", address="Colombo 03", currency="LKR", member_limit=20)
        gym_b = Gym(name="Beta Gym", address="Kandy", currency="LKR", member_limit=20)
        db.add_all([gym_a, gym_b])
        db.flush()

        owner_a = User(name="Owner Alpha", email="owner_a@doc05.com", role="owner", gym_id=gym_a.id, password_hash=pw_hash)
        coach_a1 = User(name="Coach Alpha", email="coach_a1@doc05.com", role="coach", gym_id=gym_a.id, password_hash=pw_hash)
        member_a1 = User(name="Alice Perera", email="alice@doc05.com", role="member", gym_id=gym_a.id, password_hash=pw_hash)
        member_a2 = User(name="Kasun Silva", email="kasun@doc05.com", role="member", gym_id=gym_a.id, password_hash=pw_hash)

        owner_b = User(name="Owner Beta", email="owner_b@doc05.com", role="owner", gym_id=gym_b.id, password_hash=pw_hash)
        coach_b1 = User(name="Coach Beta", email="coach_b1@doc05.com", role="coach", gym_id=gym_b.id, password_hash=pw_hash)
        member_b1 = User(name="Nimali Fernando", email="nimali@doc05.com", role="member", gym_id=gym_b.id, password_hash=pw_hash)

        db.add_all([owner_a, coach_a1, member_a1, member_a2, owner_b, coach_b1, member_b1])
        db.flush()

        db.add_all([
            GymApplication(
                gym_id=gym_a.id, owner_id=owner_a.id, requested_plan_id=free_plan.id,
                legal_name="Alpha Gym Ltd", business_email=owner_a.email, city="Colombo", status="verified",
            ),
            GymSubscription(
                gym_id=gym_a.id, plan_id=free_plan.id,
                member_limit=20, coach_limit=5, status="active",
            ),
            GymApplication(
                gym_id=gym_b.id, owner_id=owner_b.id, requested_plan_id=free_plan.id,
                legal_name="Beta Gym Ltd", business_email=owner_b.email, city="Kandy", status="verified",
            ),
            GymSubscription(
                gym_id=gym_b.id, plan_id=free_plan.id,
                member_limit=20, coach_limit=5, status="active",
            ),
        ])

        plan_basic = MembershipPlan(gym_id=gym_a.id, name="Basic Monthly", price=Decimal("4000.00"), duration_days=30, is_active=True)
        plan_vip = MembershipPlan(gym_id=gym_a.id, name="VIP Quarterly", price=Decimal("12000.00"), duration_days=90, is_active=True)
        plan_retired = MembershipPlan(gym_id=gym_a.id, name="Legacy Saver", price=Decimal("2500.00"), duration_days=30, is_active=False)
        plan_b = MembershipPlan(gym_id=gym_b.id, name="Beta Monthly", price=Decimal("6000.00"), duration_days=30, is_active=True)
        db.add_all([plan_basic, plan_vip, plan_retired, plan_b])
        db.flush()

        db.add_all([
            CoachProfile(user_id=coach_a1.id, specialty="Strength", bio="Alpha coach"),
            CoachProfile(user_id=coach_b1.id, specialty="Cardio", bio="Beta coach"),
            MemberProfile(
                user_id=member_a1.id, coach_id=coach_a1.id, membership_plan_id=plan_basic.id,
                age=25, height_cm=170.0, weight_kg=68.0, target_weight_kg=65.0,
                fitness_goal="Fitness", renewal_date=cur + timedelta(days=5),
            ),
            MemberProfile(
                user_id=member_a2.id, coach_id=coach_a1.id, membership_plan_id=plan_vip.id,
                age=30, height_cm=178.0, weight_kg=84.0, target_weight_kg=78.0,
                fitness_goal="Weight loss", renewal_date=cur - timedelta(days=5),
            ),
            MemberProfile(
                user_id=member_b1.id, coach_id=coach_b1.id, membership_plan_id=plan_b.id,
                age=27, height_cm=165.0, weight_kg=60.0, target_weight_kg=58.0,
                fitness_goal="Endurance", renewal_date=cur + timedelta(days=10),
            ),
        ])
        db.commit()

        headers = {
            "owner_a": {"Authorization": "Bearer " + create_token(owner_a)},
            "coach_a1": {"Authorization": "Bearer " + create_token(coach_a1)},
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
            "member_a1": member_a1.id,
            "member_a2": member_a2.id,
            "owner_b": owner_b.id,
            "member_b1": member_b1.id,
            "plan_basic": plan_basic.id,
            "plan_vip": plan_vip.id,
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


def test_tc_be05_01_membership_plan_listing_role_visibility_and_ordering(billing_env):
    client, _sl, ids, headers = billing_env

    owner_list = client.get("/api/v1/memberships", headers=headers["owner_a"])
    assert owner_list.status_code == 200
    owner_plans = owner_list.json()
    assert [p["id"] for p in owner_plans] == [ids["plan_retired"], ids["plan_basic"], ids["plan_vip"]]
    assert [float(p["price"]) for p in owner_plans] == [2500.0, 4000.0, 12000.0]

    for role in ("coach_a1", "member_a1"):
        res = client.get("/api/v1/memberships", headers=headers[role])
        assert res.status_code == 200
        items = res.json()
        assert [p["id"] for p in items] == [ids["plan_basic"], ids["plan_vip"]]
        assert all(p["gym_id"] == ids["gym_a"] and p["is_active"] is True for p in items)


def test_tc_be05_02_membership_plan_create_and_rbac(billing_env):
    client, _sl, ids, headers = billing_env

    payload = {
        "name": "Annual Gold",
        "price": "36000.00",
        "duration_days": 365,
        "description": "Full year access plus quarterly assessments",
    }
    created = client.post("/api/v1/memberships", headers=headers["owner_a"], json=payload)
    assert created.status_code == 201
    body = created.json()
    assert body["gym_id"] == ids["gym_a"]
    assert body["name"] == "Annual Gold"
    assert Decimal(str(body["price"])) == Decimal("36000.00")
    assert body["is_active"] is True

    for role in ("coach_a1", "member_a1"):
        denied = client.post("/api/v1/memberships", headers=headers[role], json=payload)
        assert denied.status_code == 403


def test_tc_be05_03_membership_plan_partial_update_retire_and_guards(billing_env):
    client, _sl, ids, headers = billing_env

    updated = client.patch(
        f"/api/v1/memberships/{ids['plan_basic']}",
        headers=headers["owner_a"],
        json={"price": "4500.00", "is_active": False},
    )
    assert updated.status_code == 200
    data = updated.json()
    assert Decimal(str(data["price"])) == Decimal("4500.00")
    assert data["is_active"] is False
    assert data["name"] == "Basic Monthly"
    assert data["duration_days"] == 30

    empty_patch = client.patch(
        f"/api/v1/memberships/{ids['plan_basic']}",
        headers=headers["owner_a"],
        json={},
    )
    assert empty_patch.status_code == 400
    assert "no valid fields" in empty_patch.json()["detail"].lower()

    for role in ("coach_a1", "member_a1"):
        assert client.patch(
            f"/api/v1/memberships/{ids['plan_vip']}",
            headers=headers[role],
            json={"name": "Unauthorized"},
        ).status_code == 403

    foreign = client.patch(
        f"/api/v1/memberships/{ids['plan_b']}",
        headers=headers["owner_a"],
        json={"name": "Cross Gym Edit"},
    )
    assert foreign.status_code == 404


def test_tc_be05_04_membership_schema_validation_and_strict_fields(billing_env):
    client, _sl, _ids, headers = billing_env

    invalid_payloads = [
        {"name": "Zero Price", "price": "0.00", "duration_days": 30},
        {"name": "Over Cap", "price": "10000001.00", "duration_days": 30},
        {"name": "Zero Days", "price": "1000.00", "duration_days": 0},
        {"name": "Over Year", "price": "1000.00", "duration_days": 367},
        {"name": "A", "price": "1000.00", "duration_days": 30},
        {"name": "Extra Key", "price": "1000.00", "duration_days": 30, "gym_id": 999},
    ]
    for bad in invalid_payloads:
        res = client.post("/api/v1/memberships", headers=headers["owner_a"], json=bad)
        assert res.status_code == 422


def test_tc_be05_05_payment_create_auto_amount_and_atomic_renewal(billing_env):
    client, SessionLocal, ids, headers = billing_env
    cur = today()
    p_end = cur + timedelta(days=29)

    res = client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={
            "member_id": ids["member_a1"],
            "period_start": cur.isoformat(),
            "period_end": p_end.isoformat(),
            "method": "Card",
            "reference": "POS-9001",
        },
    )
    assert res.status_code == 201
    pay = res.json()
    assert Decimal(str(pay["amount"])) == Decimal("4000.00")
    assert pay["receipt_number"] == f"SX-{pay['id']:05d}"
    assert pay["recorded_by"] == ids["owner_a"]
    assert pay["renewal_date"] == p_end.isoformat()

    with SessionLocal() as db:
        prof = db.get(MemberProfile, ids["member_a1"])
        assert prof.renewal_date == p_end

    member_view = client.get(f"/api/v1/members/{ids['member_a1']}", headers=headers["owner_a"])
    assert member_view.status_code == 200
    mv = member_view.json()
    assert mv["payment_status"] == "paid"
    assert mv["membership_status"] == "active"


def test_tc_be05_06_payment_server_amount_mismatch_rejected(billing_env):
    client, SessionLocal, ids, headers = billing_env
    cur = today()
    orig_renewal = cur + timedelta(days=5)

    bad = client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={
            "member_id": ids["member_a1"],
            "amount": "1500.00",
            "period_start": cur.isoformat(),
            "period_end": (cur + timedelta(days=29)).isoformat(),
            "method": "Cash",
        },
    )
    assert bad.status_code == 400
    assert "does not match membership plan price" in bad.json()["detail"].lower()

    with SessionLocal() as db:
        assert db.query(Payment).filter_by(member_id=ids["member_a1"]).count() == 0
        assert db.get(MemberProfile, ids["member_a1"]).renewal_date == orig_renewal

    exact = client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={
            "member_id": ids["member_a1"],
            "amount": "4000.00",
            "period_start": cur.isoformat(),
            "period_end": (cur + timedelta(days=29)).isoformat(),
            "method": "Cash",
        },
    )
    assert exact.status_code == 201
    assert Decimal(str(exact.json()["amount"])) == Decimal("4000.00")


def test_tc_be05_07_payment_overlap_and_boundary_collision_guard(billing_env):
    client, SessionLocal, ids, headers = billing_env
    cur = today()
    first_end = cur + timedelta(days=29)

    first = client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={
            "member_id": ids["member_a1"],
            "period_start": cur.isoformat(),
            "period_end": first_end.isoformat(),
            "method": "Cash",
        },
    )
    assert first.status_code == 201

    overlapping_ranges = [
        (cur, first_end),
        (cur + timedelta(days=15), cur + timedelta(days=44)),
        (first_end, cur + timedelta(days=58)),
        (cur - timedelta(days=5), cur + timedelta(days=35)),
    ]
    for ps, pe in overlapping_ranges:
        res = client.post(
            "/api/v1/payments",
            headers=headers["owner_a"],
            json={
                "member_id": ids["member_a1"],
                "period_start": ps.isoformat(),
                "period_end": pe.isoformat(),
                "method": "Card",
            },
        )
        assert res.status_code == 409
        assert "overlaps" in res.json()["detail"].lower()

    with SessionLocal() as db:
        assert db.query(Payment).filter_by(member_id=ids["member_a1"]).count() == 1
        assert db.get(MemberProfile, ids["member_a1"]).renewal_date == first_end

    next_start = cur + timedelta(days=30)
    next_end = cur + timedelta(days=59)
    adjacent = client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={
            "member_id": ids["member_a1"],
            "period_start": next_start.isoformat(),
            "period_end": next_end.isoformat(),
            "method": "Bank Transfer",
        },
    )
    assert adjacent.status_code == 201
    assert adjacent.json()["renewal_date"] == next_end.isoformat()


def test_tc_be05_08_payment_backdated_entry_preserves_later_renewal(billing_env):
    client, SessionLocal, ids, headers = billing_env
    cur = today()
    later_renewal = cur + timedelta(days=5)

    backdated = client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={
            "member_id": ids["member_a1"],
            "paid_on": (cur - timedelta(days=40)).isoformat(),
            "period_start": (cur - timedelta(days=40)).isoformat(),
            "period_end": (cur - timedelta(days=11)).isoformat(),
            "method": "Cash",
            "reference": "BACKDATE-01",
        },
    )
    assert backdated.status_code == 201
    assert backdated.json()["renewal_date"] == later_renewal.isoformat()

    with SessionLocal() as db:
        assert db.get(MemberProfile, ids["member_a1"]).renewal_date == later_renewal


def test_tc_be05_09_payment_create_rbac_and_cross_gym_isolation(billing_env):
    client, _sl, ids, headers = billing_env
    cur = today()

    for role in ("coach_a1", "member_a1"):
        denied = client.post(
            "/api/v1/payments",
            headers=headers[role],
            json={
                "member_id": ids["member_a1"],
                "period_start": cur.isoformat(),
                "period_end": (cur + timedelta(days=29)).isoformat(),
                "method": "Cash",
            },
        )
        assert denied.status_code == 403

    for target_id in (ids["member_b1"], 999999):
        missing = client.post(
            "/api/v1/payments",
            headers=headers["owner_a"],
            json={
                "member_id": target_id,
                "period_start": cur.isoformat(),
                "period_end": (cur + timedelta(days=29)).isoformat(),
                "method": "Cash",
            },
        )
        assert missing.status_code == 404


def test_tc_be05_10_payment_create_validation_rules(billing_env):
    client, _sl, ids, headers = billing_env
    cur = today()

    bad_payloads = [
        {"member_id": ids["member_a1"], "period_start": cur.isoformat(), "period_end": (cur - timedelta(days=1)).isoformat(), "method": "Cash"},
        {"member_id": ids["member_a1"], "period_start": cur.isoformat(), "period_end": (cur + timedelta(days=29)).isoformat(), "method": "Crypto"},
        {"member_id": ids["member_a1"], "amount": "-100.00", "period_start": cur.isoformat(), "period_end": (cur + timedelta(days=29)).isoformat(), "method": "Cash"},
        {"member_id": 0, "period_start": cur.isoformat(), "period_end": (cur + timedelta(days=29)).isoformat(), "method": "Cash"},
    ]
    for bad in bad_payloads:
        assert client.post("/api/v1/payments", headers=headers["owner_a"], json=bad).status_code == 422

    for idx, method in enumerate(["Cash", "Card", "Bank Transfer", "Online"]):
        ps = cur + timedelta(days=idx * 30)
        pe = ps + timedelta(days=29)
        ok = client.post(
            "/api/v1/payments",
            headers=headers["owner_a"],
            json={
                "member_id": ids["member_a1"],
                "period_start": ps.isoformat(),
                "period_end": pe.isoformat(),
                "method": method,
            },
        )
        assert ok.status_code == 201
        assert ok.json()["method"] == method


def test_tc_be05_11_payment_history_coach_blocked_and_member_self_only(billing_env):
    client, _sl, ids, headers = billing_env
    cur = today()

    client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={"member_id": ids["member_a1"], "period_start": cur.isoformat(), "period_end": (cur + timedelta(days=29)).isoformat(), "method": "Cash"},
    )
    client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={"member_id": ids["member_a2"], "period_start": cur.isoformat(), "period_end": (cur + timedelta(days=89)).isoformat(), "method": "Card"},
    )
    client.post(
        "/api/v1/payments",
        headers=headers["owner_b"],
        json={"member_id": ids["member_b1"], "period_start": cur.isoformat(), "period_end": (cur + timedelta(days=29)).isoformat(), "method": "Online"},
    )

    coach_res = client.get("/api/v1/payments", headers=headers["coach_a1"])
    assert coach_res.status_code == 403

    member_res = client.get(f"/api/v1/payments?member_id={ids['member_a2']}", headers=headers["member_a1"])
    assert member_res.status_code == 200
    assert member_res.json()["total"] == 1
    assert all(p["member_id"] == ids["member_a1"] for p in member_res.json()["items"])

    owner_res = client.get("/api/v1/payments", headers=headers["owner_a"])
    assert owner_res.status_code == 200
    assert owner_res.json()["total"] == 2
    assert {p["member_id"] for p in owner_res.json()["items"]} == {ids["member_a1"], ids["member_a2"]}


def test_tc_be05_12_payment_history_search_receipt_reference_and_method(billing_env):
    client, _sl, ids, headers = billing_env
    cur = today()

    p1 = client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={
            "member_id": ids["member_a1"],
            "period_start": cur.isoformat(),
            "period_end": (cur + timedelta(days=29)).isoformat(),
            "method": "Bank Transfer",
            "reference": "INV-BANK-77",
        },
    ).json()
    client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={
            "member_id": ids["member_a2"],
            "period_start": cur.isoformat(),
            "period_end": (cur + timedelta(days=89)).isoformat(),
            "method": "Online",
            "reference": "PAYHERE-99",
        },
    )

    by_receipt_upper = client.get(f"/api/v1/payments?search={p1['receipt_number']}", headers=headers["owner_a"]).json()
    by_receipt_lower = client.get(f"/api/v1/payments?search={p1['receipt_number'].lower()}", headers=headers["owner_a"]).json()
    by_name = client.get("/api/v1/payments?search=Kasun", headers=headers["owner_a"]).json()
    by_ref = client.get("/api/v1/payments?search=INV-BANK-77", headers=headers["owner_a"]).json()
    by_method = client.get("/api/v1/payments?search=Online", headers=headers["owner_a"]).json()

    assert by_receipt_upper["total"] == 1 and by_receipt_upper["items"][0]["id"] == p1["id"]
    assert by_receipt_lower["total"] == 1 and by_receipt_lower["items"][0]["id"] == p1["id"]
    assert by_name["total"] == 1 and by_name["items"][0]["member_id"] == ids["member_a2"]
    assert by_ref["total"] == 1 and by_ref["items"][0]["id"] == p1["id"]
    assert by_method["total"] == 1 and by_method["items"][0]["member_id"] == ids["member_a2"]


def test_tc_be05_13_payment_history_date_filters_member_filter_and_pagination(billing_env):
    client, _sl, ids, headers = billing_env
    cur = today()
    older = cur - timedelta(days=15)

    p_old = client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={
            "member_id": ids["member_a1"],
            "paid_on": older.isoformat(),
            "period_start": older.isoformat(),
            "period_end": (older + timedelta(days=10)).isoformat(),
            "method": "Cash",
        },
    ).json()
    p_new = client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={
            "member_id": ids["member_a1"],
            "paid_on": cur.isoformat(),
            "period_start": cur.isoformat(),
            "period_end": (cur + timedelta(days=29)).isoformat(),
            "method": "Card",
        },
    ).json()
    client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={
            "member_id": ids["member_a2"],
            "paid_on": cur.isoformat(),
            "period_start": cur.isoformat(),
            "period_end": (cur + timedelta(days=89)).isoformat(),
            "method": "Online",
        },
    )

    page1 = client.get(f"/api/v1/payments?member_id={ids['member_a1']}&limit=1&offset=0", headers=headers["owner_a"]).json()
    page2 = client.get(f"/api/v1/payments?member_id={ids['member_a1']}&limit=1&offset=1", headers=headers["owner_a"]).json()
    assert page1["total"] == 2 and page1["items"][0]["id"] == p_new["id"]
    assert page2["total"] == 2 and page2["items"][0]["id"] == p_old["id"]

    date_filtered = client.get(f"/api/v1/payments?from_date={cur.isoformat()}&to_date={cur.isoformat()}", headers=headers["owner_a"]).json()
    assert date_filtered["total"] == 2

    invalid_range = client.get(
        f"/api/v1/payments?from_date={cur.isoformat()}&to_date={older.isoformat()}",
        headers=headers["owner_a"],
    )
    assert invalid_range.status_code == 422


def test_tc_be05_14_payment_summary_owner_monthly_vs_all_time_and_isolation(billing_env):
    client, _sl, ids, headers = billing_env
    cur = today()
    prev_month_day = cur.replace(day=1) - timedelta(days=5)

    client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={
            "member_id": ids["member_a1"],
            "paid_on": prev_month_day.isoformat(),
            "period_start": (prev_month_day - timedelta(days=10)).isoformat(),
            "period_end": prev_month_day.isoformat(),
            "method": "Cash",
        },
    )
    client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={
            "member_id": ids["member_a2"],
            "paid_on": cur.isoformat(),
            "period_start": cur.isoformat(),
            "period_end": (cur + timedelta(days=89)).isoformat(),
            "method": "Card",
        },
    )
    client.post(
        "/api/v1/payments",
        headers=headers["owner_b"],
        json={
            "member_id": ids["member_b1"],
            "paid_on": cur.isoformat(),
            "period_start": cur.isoformat(),
            "period_end": (cur + timedelta(days=29)).isoformat(),
            "method": "Online",
        },
    )

    summary = client.get("/api/v1/payments/summary", headers=headers["owner_a"])
    assert summary.status_code == 200
    s = summary.json()
    assert s["gym_id"] == ids["gym_a"]
    assert s["total_count"] == 2
    assert Decimal(str(s["total_amount"])) == Decimal("16000.00")
    assert s["current_month_count"] == 1
    assert Decimal(str(s["current_month_amount"])) == Decimal("12000.00")


def test_tc_be05_15_payment_summary_member_self_scope_and_coach_blocked(billing_env):
    client, _sl, ids, headers = billing_env
    cur = today()
    prev_month_day = cur.replace(day=1) - timedelta(days=5)

    client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={
            "member_id": ids["member_a1"],
            "paid_on": prev_month_day.isoformat(),
            "period_start": (prev_month_day - timedelta(days=10)).isoformat(),
            "period_end": prev_month_day.isoformat(),
            "method": "Cash",
        },
    )
    client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={
            "member_id": ids["member_a1"],
            "paid_on": cur.isoformat(),
            "period_start": cur.isoformat(),
            "period_end": (cur + timedelta(days=29)).isoformat(),
            "method": "Card",
        },
    )
    client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={
            "member_id": ids["member_a2"],
            "paid_on": cur.isoformat(),
            "period_start": cur.isoformat(),
            "period_end": (cur + timedelta(days=89)).isoformat(),
            "method": "Online",
        },
    )

    assert client.get("/api/v1/payments/summary", headers=headers["coach_a1"]).status_code == 403

    member_sum = client.get("/api/v1/payments/summary", headers=headers["member_a1"])
    assert member_sum.status_code == 200
    ms = member_sum.json()
    assert ms["total_count"] == 2
    assert Decimal(str(ms["total_amount"])) == Decimal("8000.00")
    assert ms["current_month_count"] == 1
    assert Decimal(str(ms["current_month_amount"])) == Decimal("4000.00")


def test_tc_be05_16_payment_preserves_plan_price_snapshot_after_plan_edit(billing_env):
    client, _sl, ids, headers = billing_env
    cur = today()

    first = client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={
            "member_id": ids["member_a1"],
            "period_start": cur.isoformat(),
            "period_end": (cur + timedelta(days=29)).isoformat(),
            "method": "Cash",
        },
    )
    assert first.status_code == 201
    first_id = first.json()["id"]

    plan_edit = client.patch(
        f"/api/v1/memberships/{ids['plan_basic']}",
        headers=headers["owner_a"],
        json={"price": "5500.00"},
    )
    assert plan_edit.status_code == 200

    second = client.post(
        "/api/v1/payments",
        headers=headers["owner_a"],
        json={
            "member_id": ids["member_a1"],
            "period_start": (cur + timedelta(days=30)).isoformat(),
            "period_end": (cur + timedelta(days=59)).isoformat(),
            "method": "Card",
        },
    )
    assert second.status_code == 201
    assert Decimal(str(second.json()["amount"])) == Decimal("5500.00")

    history = client.get(f"/api/v1/payments?member_id={ids['member_a1']}", headers=headers["owner_a"]).json()["items"]
    by_id = {row["id"]: Decimal(str(row["amount"])) for row in history}
    assert by_id[first_id] == Decimal("4000.00")
    assert by_id[second.json()["id"]] == Decimal("5500.00")
