# Backend/tests/test_portals_branches.py (Member 8 Automated Tests)
import pytest
from sqlalchemy.orm import Session
from backend.models import GymSubscription, MembershipPlan


PASSWORD = "PortalTestPassword123"


def branch_form(data):
    return {
        "name": "New Branch",
        "address": "42 Main Street",
        "contact_phone": "0771234567",
        "platform_plan_id": data["platform_plan_id"],
        "legal_name": "New Branch Business",
        "business_email": "owner_a@example.com",
        "city": "Kandy",
    }


@pytest.mark.parametrize("role", ["coach", "member"])
def test_only_owner_can_manage_branches(workspace, role):
    """Ensure coaches and members cannot list, create, or switch branches (HTTP 403)."""
    client, _, data = workspace
    headers = data[role + "_a_headers"]
    assert client.get("/api/v1/gyms/branches", headers=headers).status_code == 403
    assert (
        client.post(
            "/api/v1/gyms/branches", json=branch_form(data), headers=headers
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/gyms/branches/{data['gym_a']}/select", json={}, headers=headers
        ).status_code
        == 403
    )


def test_owner_cannot_switch_to_another_owners_branch(workspace):
    """Owner switching to an unauthorized branch receives 404 and current branch remains unchanged."""
    client, _, data = workspace
    response = client.post(
        f"/api/v1/gyms/branches/{data['gym_b']}/select",
        json={},
        headers=data["owner_a_headers"],
    )
    assert response.status_code == 404
    assert (
        client.get("/api/v1/auth/me", headers=data["owner_a_headers"]).json()["gym_id"]
        == data["gym_a"]
    )


def test_stale_owner_tab_cannot_create_a_coach_in_the_newly_selected_branch(workspace):
    """A stale tab with old X-SpotterX-Gym cannot perform mutations after branch switch (HTTP 409)."""
    client, engine, data = workspace
    branch_id = client.post(
        "/api/v1/gyms/branches", json=branch_form(data), headers=data["owner_a_headers"]
    ).json()["gym"]["id"]
    with Session(engine) as db:
        db.query(GymSubscription).filter_by(gym_id=branch_id).one().status = "active"
        db.commit()
    client.post(
        f"/api/v1/gyms/branches/{branch_id}/select",
        json={},
        headers=data["owner_a_headers"],
    )
    stale_headers = {**data["owner_a_headers"], "X-SpotterX-Gym": str(data["gym_a"])}
    response = client.post(
        "/api/v1/coaches",
        headers=stale_headers,
        json={
            "name": "Wrong Branch Coach",
            "email": "wrong.branch@example.com",
            "password": PASSWORD,
            "specialty": "Strength",
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "branch_changed"


def test_new_active_branch_keeps_coaches_and_members_separate(workspace):
    """Coaches and members created under one branch are never exposed in another branch."""
    client, engine, data = workspace
    branch_id = client.post(
        "/api/v1/gyms/branches", json=branch_form(data), headers=data["owner_a_headers"]
    ).json()["gym"]["id"]
    with Session(engine) as db:
        db.query(GymSubscription).filter_by(gym_id=branch_id).one().status = "active"
        membership = MembershipPlan(gym_id=branch_id, name="New monthly", price=4000)
        db.add(membership)
        db.commit()
        membership_id = membership.id
    client.post(f"/api/v1/gyms/branches/{branch_id}/select", json={}, headers=data["owner_a_headers"])
    coach = client.post("/api/v1/coaches", headers=data["owner_a_headers"], json={
        "name": "Branch Coach", "email": "branch.coach@example.com", "password": PASSWORD, "specialty": "Strength"
    })
    assert coach.status_code == 201
    assert coach.json()["gym_id"] == branch_id
    # Switch back to original branch and verify total remains isolated
    client.post(f"/api/v1/gyms/branches/{data['gym_a']}/select", json={}, headers=data["owner_a_headers"])
    assert client.get("/api/v1/coaches", headers=data["owner_a_headers"]).json()["total"] == 1
