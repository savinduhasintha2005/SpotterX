"""Verification tests for S3-COMMS-API (notifications, schedule requests, and support replies)."""

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.dependencies import get_current_user
from backend.main import app
from backend.models import (
    Gym, GymSubscription, MemberProfile, MembershipPlan, Notification, PlatformPlan, User,
)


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
        "other_coach": User(gym_id=gym_b.id, name="Coach B", email="cb@e.com", password_hash="x", role="coach"),
        "other_owner": User(gym_id=gym_b.id, name="Owner B", email="ob@e.com", password_hash="x", role="owner"),
    }
    membership = MembershipPlan(gym_id=gym_a.id, name="Monthly", price=1000)
    db.add_all([*users.values(), membership])
    db.flush()
    db.add(MemberProfile(
        user_id=users["member"].id, coach_id=users["coach"].id, membership_plan_id=membership.id,
        age=25, height_cm=170, weight_kg=70, target_weight_kg=68,
        fitness_goal="Strength", renewal_date=users["member"].joined_on,
    ))
    db.commit()

    def override_db():
        yield db

    def override_user(request: Request):
        return users[request.headers.get("X-Test-User", "member")]

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = override_user
    client = TestClient(app)

    try:
        yield client, db, gym_a, gym_b, users
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_read_and_read_all_are_scoped_to_current_account(env):
    client, db, _, _, users = env
    n_member = Notification(user_id=users["member"].id, title="M1", message="hi", kind="general")
    n_coach = Notification(user_id=users["coach"].id, title="C1", message="hi", kind="general")
    db.add_all([n_member, n_coach])
    db.commit()

    res = client.get("/api/v1/notifications", headers={"X-Test-User": "member"})
    assert res.status_code == 200
    assert [item["id"] for item in res.json()] == [n_member.id]

    cross = client.patch(
        f"/api/v1/notifications/{n_coach.id}/read",
        headers={"X-Test-User": "member"},
    )
    assert cross.status_code == 403

    read_all = client.post("/api/v1/notifications/read-all", headers={"X-Test-User": "member"})
    assert read_all.status_code == 200
    assert read_all.json()["unread_count"] == 0

    coach_summary = client.get("/api/v1/notifications/summary", headers={"X-Test-User": "coach"})
    assert coach_summary.status_code == 200
    assert coach_summary.json()["unread_count"] == 1


def test_schedule_request_notifies_coach_and_blocks_wrong_gym(env):
    client, _, gym_a, _, users = env

    ok = client.post(
        "/api/v1/notifications/schedule-requests",
        headers={"X-Test-User": "member"},
        json={
            "coach_id": users["coach"].id,
            "gym_id": gym_a.id,
            "goal": "Strength",
            "days_per_week": 4,
            "notes": "Morning slot",
        },
    )
    assert ok.status_code == 201
    assert ok.json()["notification"]["user_id"] == users["coach"].id
    request_id = ok.json()["schedule_request"]["id"]
    endpoint = "/api/v1/notifications/schedule-requests"
    assigned = client.get(endpoint, headers={"X-Test-User": "coach"})
    assert assigned.json()["items"][0]["id"] == request_id
    assert client.get(endpoint, headers={"X-Test-User": "other_coach"}).json()["total"] == 0
    decision = client.patch(
        f"{endpoint}/{request_id}",
        headers={"X-Test-User": "coach"},
        json={"status": "accepted"},
    )
    assert decision.status_code == 200
    assert client.get(endpoint).json()["items"][0]["status"] == "accepted"

    wrong_gym = client.post(
        "/api/v1/notifications/schedule-requests",
        headers={"X-Test-User": "member"},
        json={
            "coach_id": users["other_coach"].id,
            "gym_id": gym_a.id,
            "goal": "Strength",
            "days_per_week": 3,
        },
    )
    assert wrong_gym.status_code == 403


def test_support_ticket_and_reply_notify_requester_and_block_member_reply(env):
    client, _, gym_a, _, users = env

    created = client.post(
        "/api/v1/notifications/support",
        headers={"X-Test-User": "member"},
        json={
            "gym_id": gym_a.id,
            "subject": "Locker access",
            "message": "Need locker reset",
        },
    )
    assert created.status_code == 201
    ticket_id = created.json()["ticket"]["id"]
    ticket_list = "/api/v1/notifications/support"
    assert client.get(ticket_list, headers={"X-Test-User": "coach"}).json()["total"] == 0
    assert client.get(ticket_list, headers={"X-Test-User": "other_owner"}).json()["total"] == 0
    assert client.get(ticket_list, headers={"X-Test-User": "owner"}).json()["items"][0]["id"] == ticket_id

    denied = client.post(
        f"/api/v1/notifications/support/{ticket_id}/reply",
        headers={"X-Test-User": "member"},
        json={"reply": "Self reply"},
    )
    assert denied.status_code == 403

    replied = client.post(
        f"/api/v1/notifications/support/{ticket_id}/reply",
        headers={"X-Test-User": "owner"},
        json={"reply": "Reset complete"},
    )
    assert replied.status_code == 201
    assert replied.json()["ticket"]["status"] == "answered"
    assert replied.json()["notification"]["user_id"] == users["member"].id
    assert client.get(ticket_list).json()["items"][0]["reply"] == "Reset complete"
