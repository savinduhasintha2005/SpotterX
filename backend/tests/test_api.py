from backend.config import csrf_cookie_name, session_cookie_name


def test_browser_session_requires_csrf_and_is_revoked_by_logout(client, sample):
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "owner@example.com",
            "password": "StudyPassword1234",
            "role": "owner",
        },
    )
    assert response.status_code == 200
    assert client.cookies.get(session_cookie_name())
    assert "httponly" in response.headers["set-cookie"].lower()
    assert client.get("/api/v1/auth/me").json()["id"] == sample["owner"]["id"]
    assert client.post("/api/v1/auth/logout").status_code == 403

    csrf = client.cookies.get(csrf_cookie_name())
    assert client.post("/api/v1/auth/logout", headers={"X-XSRF-TOKEN": csrf}).status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_cross_gym_and_unassigned_member_privacy(client, sample):
    member_id = sample["member"]["id"]
    for key in ["other_owner", "other_coach", "unassigned_coach", "other_member"]:
        assert (
            client.get(
                f"/api/v1/members/{member_id}", headers=sample[key]["headers"]
            ).status_code
            == 404
        )
    assert (
        client.get(
            f"/api/v1/members/{member_id}", headers=sample["coach"]["headers"]
        ).status_code
        == 200
    )
    roster = client.get(
        "/api/v1/coaches/me/members", headers=sample["coach"]["headers"]
    ).json()
    assert [member["id"] for member in roster["items"]] == [member_id]


def test_coach_deactivation_requires_reassignment(client, sample):
    form = {
        "name": "Coach",
        "phone": "",
        "specialty": "Strength",
        "bio": "",
        "is_active": False,
    }
    assert (
        client.patch(
            "/api/v1/coaches/" + str(sample["coach"]["id"]),
            json=form,
            headers=sample["owner"]["headers"],
        ).status_code
        == 409
    )



def test_sprint_one_keeps_later_feature_routes_in_preview(client, sample):
    paths = client.get("/openapi.json").json()["paths"]
    assert not {
        "/api/v1/admin/gyms",
        "/api/v1/attendance",
        "/api/v1/memberships",
        "/api/v1/notifications",
        "/api/v1/notifications/summary",
        "/api/v1/progress/{member_id}",
    }.intersection(paths)

    for role in ("owner", "coach"):
        response = client.get(
            "/api/v1/members/membership-options", headers=sample[role]["headers"]
        )
        assert response.status_code == 200
        assert [plan["id"] for plan in response.json()] == [sample["plan_id"]]

    response = client.get(
        "/api/v1/members/membership-options", headers=sample["member"]["headers"]
    )
    assert response.status_code == 403
