"""Tests for S3-M1 workout assignment, calendar interval and dated revision APIs."""

import os
import tempfile
import unittest
from datetime import timedelta

os.environ.setdefault("SPOTTERX_ENV_FILE", "")
os.environ["APP_ENV"] = "testing"

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from backend.bootstrap import ensure_plans
from backend.database import Base, get_db
from backend.main import app
from backend.models import (
    CoachProfile,
    CompletedSet,
    Gym,
    GymApplication,
    GymSubscription,
    MemberProfile,
    MembershipPlan,
    Notification,
    PlatformPlan,
    User,
    WorkoutPlan,
    WorkoutSession,
)
from backend.security import create_token, hash_password
from backend.time import today


def _workout_payload(member_id, scheduled_date, title="Upper Strength", sets=3):
    return {
        "member_id": member_id,
        "scheduled_date": str(scheduled_date),
        "title": title,
        "category": "Strength",
        "duration_minutes": 45,
        "notes": "Keep controlled tempo.",
        "exercises": [
            {
                "name": "Bench Press",
                "demo_key": "bench-press",
                "sets": sets,
                "reps": "8-10",
                "rest_seconds": 90,
                "instructions": "Touch mid-chest.",
            },
            {
                "name": "Barbell Row",
                "demo_key": "barbell-row",
                "sets": 3,
                "reps": "10",
                "rest_seconds": 60,
                "instructions": "Keep back neutral.",
            },
        ],
    }


class WorkoutPlanApiTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        os.environ["STORAGE_DRIVER"] = "local"
        os.environ["LOCAL_STORAGE_PATH"] = os.path.join(self.tmpdir.name, "receipts")
        db_path = os.path.join(self.tmpdir.name, "workouts_test.sqlite")
        self.engine = create_engine(
            f"sqlite:///{db_path}",
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(self.engine, "connect")
        def _fk(conn, _record):
            conn.execute("PRAGMA foreign_keys=ON")

        Base.metadata.create_all(self.engine)
        pw = hash_password("StudyPassword1234")
        with Session(self.engine) as db:
            ensure_plans(db)
            gym_a = Gym(name="Gym A", address="Colombo")
            gym_b = Gym(name="Gym B", address="Galle")
            db.add_all([gym_a, gym_b])
            db.flush()
            plan_a = MembershipPlan(gym_id=gym_a.id, name="Monthly", price=4900)
            plan_b = MembershipPlan(gym_id=gym_b.id, name="Monthly", price=5900)
            db.add_all([plan_a, plan_b])
            db.flush()

            users = {}
            for key, role, gym in [
                ("owner", "owner", gym_a),
                ("coach", "coach", gym_a),
                ("unassigned_coach", "coach", gym_a),
                ("other_coach", "coach", gym_b),
                ("member", "member", gym_a),
                ("second_member", "member", gym_a),
                ("unassigned_member", "member", gym_a),
                ("other_member", "member", gym_b),
                ("admin", "platform_admin", None),
            ]:
                u = User(
                    name=key.replace("_", " ").title(),
                    email=f"{key}@example.com",
                    role=role,
                    gym_id=gym.id if gym else None,
                    password_hash=pw,
                )
                db.add(u)
                db.flush()
                users[key] = u
                if role == "coach":
                    db.add(CoachProfile(user_id=u.id))

            for member_key, coach_key, mplan in [
                ("member", "coach", plan_a),
                ("second_member", "coach", plan_a),
                ("unassigned_member", "unassigned_coach", plan_a),
                ("other_member", "other_coach", plan_b),
            ]:
                db.add(
                    MemberProfile(
                        user_id=users[member_key].id,
                        coach_id=users[coach_key].id,
                        membership_plan_id=mplan.id,
                        age=25,
                        height_cm=175,
                        weight_kg=75,
                        target_weight_kg=70,
                        fitness_goal="Strength",
                        renewal_date=today() + timedelta(days=15),
                    )
                )

            free_plan = db.query(PlatformPlan).filter(PlatformPlan.slug == "free").one()
            for gym, owner_user in [(gym_a, users["owner"]), (gym_b, users["other_coach"])]:
                db.add(
                    GymApplication(
                        gym_id=gym.id,
                        owner_id=owner_user.id,
                        requested_plan_id=free_plan.id,
                        legal_name=gym.name,
                        business_email=owner_user.email,
                        city="Colombo",
                        status="verified",
                    )
                )
                db.add(
                    GymSubscription(
                        gym_id=gym.id,
                        plan_id=free_plan.id,
                        status="active",
                        member_limit=100,
                        coach_limit=5,
                    )
                )
            db.commit()
            self.ids = {k: u.id for k, u in users.items()}
            self.headers = {
                k: {"Authorization": "Bearer " + create_token(u)}
                for k, u in users.items()
            }

        def override_db():
            with Session(self.engine, autoflush=False, expire_on_commit=False) as db:
                yield db

        app.dependency_overrides[get_db] = override_db
        self.client_cm = TestClient(app)
        self.client = self.client_cm.__enter__()

    def tearDown(self):
        self.client_cm.__exit__(None, None, None)
        app.dependency_overrides.clear()
        self.engine.dispose()
        self.tmpdir.cleanup()

    def test_assigned_coach_can_create_list_detail_edit_and_copy(self):
        d1 = today()
        d2 = d1 + timedelta(days=2)
        created = self.client.post(
            "/api/v1/workouts",
            json=_workout_payload(self.ids["member"], d1),
            headers=self.headers["coach"],
        )
        self.assertEqual(created.status_code, 201, created.text)
        w1 = created.json()
        self.assertEqual(w1["exercise_count"], 2)
        self.assertEqual(w1["total_sets"], 6)
        self.assertFalse(w1["started"])

        # Calendar interval list (details=false)
        listing = self.client.get(
            f"/api/v1/workouts?date_from={d1}&date_to={d2}&details=false",
            headers=self.headers["member"],
        )
        self.assertEqual(listing.status_code, 200, listing.text)
        self.assertEqual(listing.json()["total"], 1)
        self.assertEqual(listing.json()["items"][0]["exercises"], [])

        # Invalid interval rejects
        bad_interval = self.client.get(
            f"/api/v1/workouts?date_from={d2}&date_to={d1}",
            headers=self.headers["coach"],
        )
        self.assertEqual(bad_interval.status_code, 422)

        # Detail read
        detail = self.client.get(f"/api/v1/workouts/{w1['id']}", headers=self.headers["member"])
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(len(detail.json()["exercises"]), 2)

        # Update before started
        updated = self.client.patch(
            f"/api/v1/workouts/{w1['id']}",
            json=_workout_payload(self.ids["member"], d2, title="Updated Upper", sets=4),
            headers=self.headers["coach"],
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["title"], "Updated Upper")
        self.assertEqual(updated.json()["total_sets"], 7)

        # Copy to another roster member
        copied = self.client.post(
            f"/api/v1/workouts/{w1['id']}/copy",
            json={"member_id": self.ids["second_member"], "scheduled_date": str(d2)},
            headers=self.headers["coach"],
        )
        self.assertEqual(copied.status_code, 201, copied.text)
        self.assertNotEqual(copied.json()["id"], w1["id"])
        self.assertEqual(copied.json()["member_id"], self.ids["second_member"])

    def test_role_roster_and_validation_rejections(self):
        d1 = today()
        payload = _workout_payload(self.ids["member"], d1)
        for role in ("owner", "member", "admin"):
            self.assertEqual(
                self.client.post("/api/v1/workouts", json=payload, headers=self.headers[role]).status_code,
                403,
            )

        # Unassigned member cannot be assigned by coach
        self.assertEqual(
            self.client.post(
                "/api/v1/workouts",
                json=_workout_payload(self.ids["unassigned_member"], d1),
                headers=self.headers["coach"],
            ).status_code,
            404,
        )

        # Invalid exercise sets / empty exercises reject
        bad_sets = _workout_payload(self.ids["member"], d1, sets=11)
        self.assertEqual(
            self.client.post("/api/v1/workouts", json=bad_sets, headers=self.headers["coach"]).status_code,
            422,
        )
        no_ex = {**payload, "exercises": []}
        self.assertEqual(
            self.client.post("/api/v1/workouts", json=no_ex, headers=self.headers["coach"]).status_code,
            422,
        )

    def test_started_plan_revision_creates_new_id_and_preserves_original_sets(self):
        d1 = today()
        original = self.client.post(
            "/api/v1/workouts",
            json=_workout_payload(self.ids["member"], d1),
            headers=self.headers["coach"],
        ).json()
        exercise_id = original["exercises"][0]["id"]

        # Simulate started workout session + logged set
        with Session(self.engine) as db:
            sess = WorkoutSession(
                workout_plan_id=original["id"],
                member_id=self.ids["member"],
                session_date=d1,
            )
            db.add(sess)
            db.flush()
            db.add(
                CompletedSet(
                    session_id=sess.id,
                    exercise_id=exercise_id,
                    set_number=1,
                    actual_reps=10,
                    weight_kg=60.0,
                )
            )
            db.commit()

        # In-place update must reject with 409
        blocked_edit = self.client.patch(
            f"/api/v1/workouts/{original['id']}",
            json=_workout_payload(self.ids["member"], d1, title="Should Fail"),
            headers=self.headers["coach"],
        )
        self.assertEqual(blocked_edit.status_code, 409)

        # Revision rejects past date & wrong member & unauthorized roles
        past = _workout_payload(self.ids["member"], d1 - timedelta(days=1))
        self.assertEqual(
            self.client.post(
                f"/api/v1/workouts/{original['id']}/revisions",
                json=past,
                headers=self.headers["coach"],
            ).status_code,
            422,
        )
        wrong_member = _workout_payload(self.ids["second_member"], d1 + timedelta(days=1))
        self.assertEqual(
            self.client.post(
                f"/api/v1/workouts/{original['id']}/revisions",
                json=wrong_member,
                headers=self.headers["coach"],
            ).status_code,
            422,
        )
        for role in ("unassigned_coach", "other_coach"):
            self.assertEqual(
                self.client.post(
                    f"/api/v1/workouts/{original['id']}/revisions",
                    json=_workout_payload(self.ids["member"], d1),
                    headers=self.headers[role],
                ).status_code,
                404,
            )

        # Valid dated revision creates new ID and keeps original sets intact
        rev_resp = self.client.post(
            f"/api/v1/workouts/{original['id']}/revisions",
            json=_workout_payload(self.ids["member"], d1 + timedelta(days=1), title="Revised Plan", sets=5),
            headers=self.headers["coach"],
        )
        self.assertEqual(rev_resp.status_code, 201, rev_resp.text)
        revised = rev_resp.json()
        self.assertNotEqual(revised["id"], original["id"])
        self.assertEqual(revised["revised_from_id"], original["id"])
        self.assertFalse(revised["started"])

        original_after = self.client.get(
            f"/api/v1/workouts/{original['id']}", headers=self.headers["member"]
        ).json()
        self.assertTrue(original_after["started"])
        self.assertEqual(len(original_after["completed_sets"]), 1)
        self.assertEqual(original_after["completed_sets"][0]["actual_reps"], 10)

        with Session(self.engine) as db:
            notes = db.query(Notification).filter(Notification.user_id == self.ids["member"]).all()
            self.assertTrue(any(n.title == "Your workout plan has been revised" for n in notes))


if __name__ == "__main__":
    unittest.main()
