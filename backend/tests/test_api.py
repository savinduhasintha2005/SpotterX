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
                f"/api/v1/progress/{member_id}", headers=sample[key]["headers"]
            ).status_code
            == 404
        )
        assert (
            client.get(
                f"/api/v1/attendance?member_id={member_id}",
                headers=sample[key]["headers"],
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
