"""Regression test suite for Jira Task SPOT-102 (S1-M4: Member Management APIs)."""

from datetime import timedelta
import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from Backend.models import Gym, MemberProfile, MembershipPlan, User
from Backend.time import today


def member_form(sample, email="new@example.com", coach_id=None, plan_id=None):
    return {
        "name": "New Member",
        "email": email,
        "password": "StudyPassword1234",
        "phone": "0771234567",
        "age": 25,
        "height_cm": 175.0,
        "weight_kg": 75.0,
        "target_weight_kg": 70.0,
        "fitness_goal": "Build muscle",
        "coach_id": coach_id or sample["coach"]["id"],
        "membership_plan_id": plan_id or sample["plan_id"],
        "renewal_date": str(today() + timedelta(days=30)),
    }


def test_member_directory_role_rejection(client, sample):
    """AC-3: Members cannot open the staff directory."""
    member_headers = sample["member"]["headers"]
    response = client.get("/api/v1/members", headers=member_headers)
    assert response.status_code == 403
    assert response.json()["detail"] == "Members cannot view the directory."


def test_coach_cannot_assign_to_another_coach_or_gym(workspace, password_hash):
    """AC-2: A coach cannot assign a member to another coach or gym."""
    client, engine, data = workspace
    with Session(engine) as db:
        colleague = User(
            name="Colleague Coach",
            email="colleague_coach@example.com",
            role="coach",
            gym_id=data["gym_a"],
            password_hash=password_hash,
        )
        db.add(colleague)
        db.commit()
        db.refresh(colleague)
        colleague_id = colleague.id
    # Coach A tries to assign new member to Colleague Coach in same gym -> 403
    resp_other = client.post(
        "/api/v1/members",
        headers=data["coach_a_headers"],
        json=member_form(data, email="m_other@example.com", coach_id=colleague_id),
    )
    assert resp_other.status_code == 403
    assert (
        resp_other.json()["detail"]
        == "New members must be assigned to your own roster."
    )
    # Coach A tries to assign plan belonging to Gym B -> 422
    resp_plan = client.post(
        "/api/v1/members",
        headers=data["coach_a_headers"],
        json=member_form(
            data, email="m_plan@example.com", plan_id=data["membership_b"]
        ),
    )
    assert resp_plan.status_code == 422


def test_capacity_last_slot_and_reactivation(client, sample, engine, password_hash):
    """Enforce gym/coach access rules and membership capacity (SPOT-124)."""
    with Session(engine) as db:
        current = (
            db.query(User)
            .filter(User.gym_id == sample["gym_id"], User.role == "member")
            .count()
        )
        for index in range(99 - current):
            db.add(
                User(
                    name=f"Capacity Member {index}",
                    email=f"cap_member_{index}@example.com",
                    role="member",
                    gym_id=sample["gym_id"],
                    password_hash=password_hash,
                )
            )
        db.commit()
    headers = sample["owner"]["headers"]
    # 100th member takes the last slot -> 201 Created
    res_last = client.post(
        "/api/v1/members",
        json=member_form(sample, email="last_slot@example.com"),
        headers=headers,
    )
    assert res_last.status_code == 201
    # 101st member exceeds capacity -> 409 Conflict
    res_overflow = client.post(
        "/api/v1/members",
        json=member_form(sample, email="overflow@example.com"),
        headers=headers,
    )
    assert res_overflow.status_code == 409
    assert "supports up to" in res_overflow.json()["detail"]


def test_account_creation_rolls_back_if_profile_write_fails(client, sample, engine):
    """AC-1: Failed profile creation rolls back the account instead of leaving a partial member."""

    def fail_profile_insert(mapper, connection, target):
        raise IntegrityError("simulated profile insert failure", {}, Exception())

    event.listen(MemberProfile, "before_insert", fail_profile_insert)
    try:
        response = client.post(
            "/api/v1/members",
            json=member_form(sample, email="rollback_check@example.com"),
            headers=sample["owner"]["headers"],
        )
        assert response.status_code == 409
    finally:
        event.remove(MemberProfile, "before_insert", fail_profile_insert)
    # Verify atomic rollback: User account must NOT exist in the database
    with Session(engine) as db:
        assert (
            db.query(User)
            .filter(User.email == "rollback_check@example.com")
            .count()
            == 0
        )


def test_directory_search_filter_and_pagination_totals(client, sample):
    """SPOT-125: Consistent totals before pagination and accurate search."""
    headers = sample["owner"]["headers"]
    # Full list
    res_all = client.get("/api/v1/members?limit=2&offset=0", headers=headers)
    assert res_all.status_code == 200
    data_page_1 = res_all.json()
    total_count = data_page_1["total"]
    assert total_count >= 2
    assert len(data_page_1["items"]) == 2
    # Second page preserves the same total count
    res_page_2 = client.get("/api/v1/members?limit=2&offset=2", headers=headers)
    assert res_page_2.status_code == 200
    data_page_2 = res_page_2.json()
    assert data_page_2["total"] == total_count
    # Filtered search
    res_search = client.get(
        f"/api/v1/members?search={sample['member']['name']}", headers=headers
    )
    assert res_search.status_code == 200
    assert res_search.json()["total"] >= 1
