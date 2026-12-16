"""Tests for S2-M7 role-scoped dashboard aggregates and query budgets."""

import unittest
from datetime import timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.dependencies import gym_user
from backend.main import app
from backend.models import (
    Attendance,
    Gym,
    MemberProfile,
    MembershipPlan,
    Payment,
    ScheduleRequest,
    User,
    WorkoutPlan,
    WorkoutSession,
)
from backend.services.DashboardService import owner_revenue, summary
from backend.time import now, today


def _make_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    return engine, SessionLocal


def _count_queries(engine, fn):
    queries = []

    def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        queries.append(statement)

    event.listen(engine, "before_cursor_execute", before_cursor_execute)
    try:
        result = fn()
    finally:
        event.remove(engine, "before_cursor_execute", before_cursor_execute)
    return result, len(queries)


class DashboardApiTests(unittest.TestCase):
    def setUp(self):
        self.engine, SessionLocal = _make_session()
        self.db = SessionLocal()
        self.current = today()
        self.month_start = self.current.replace(day=1)

        self.gym_a = Gym(name="Gym A", address="Colombo", currency="LKR")
        self.gym_b = Gym(name="Gym B", address="Kandy", currency="LKR")
        self.db.add_all([self.gym_a, self.gym_b])
        self.db.flush()

        self.plan_a = MembershipPlan(
            gym_id=self.gym_a.id, name="Monthly", price=Decimal("4900.00")
        )
        self.plan_b = MembershipPlan(
            gym_id=self.gym_b.id, name="Monthly", price=Decimal("7000.00")
        )
        self.db.add_all([self.plan_a, self.plan_b])
        self.db.flush()

        self.owner_a = User(
            gym_id=self.gym_a.id,
            name="Owner A",
            email="ownera@example.com",
            password_hash="x",
            role="owner",
        )
        self.coach_a1 = User(
            gym_id=self.gym_a.id,
            name="Coach A1",
            email="coacha1@example.com",
            password_hash="x",
            role="coach",
        )
        self.coach_a2 = User(
            gym_id=self.gym_a.id,
            name="Coach A2",
            email="coacha2@example.com",
            password_hash="x",
            role="coach",
        )
        self.member_b = User(
            gym_id=self.gym_b.id,
            name="Member B",
            email="memberb@example.com",
            password_hash="x",
            role="member",
        )
        self.db.add_all([self.owner_a, self.coach_a1, self.coach_a2, self.member_b])
        self.db.flush()

        self.member_a1 = User(
            gym_id=self.gym_a.id,
            name="Member A1",
            email="membera1@example.com",
            password_hash="x",
            role="member",
        )
        self.member_a2 = User(
            gym_id=self.gym_a.id,
            name="Member A2",
            email="membera2@example.com",
            password_hash="x",
            role="member",
        )
        self.other_coach_member = User(
            gym_id=self.gym_a.id,
            name="Other Coach Member",
            email="othercoach@example.com",
            password_hash="x",
            role="member",
        )
        self.db.add_all([self.member_a1, self.member_a2, self.other_coach_member])
        self.db.flush()

        for account, coach_id, renewal_offset in [
            (self.member_a1, self.coach_a1.id, 15),
            (self.member_a2, self.coach_a1.id, -2),
            (self.other_coach_member, self.coach_a2.id, 10),
        ]:
            self.db.add(
                MemberProfile(
                    user_id=account.id,
                    coach_id=coach_id,
                    membership_plan_id=self.plan_a.id,
                    age=25,
                    height_cm=175,
                    weight_kg=70,
                    target_weight_kg=68,
                    fitness_goal="Strength",
                    renewal_date=self.current + timedelta(days=renewal_offset),
                )
            )
        self.db.commit()

    def tearDown(self):
        app.dependency_overrides.clear()
        self.db.close()
        self.engine.dispose()

    def test_owner_dashboard_uses_recorded_revenue(self):
        # Zero payments -> monthly_revenue must be 0 even with a 4900 plan assigned.
        empty_res = summary(self.db, self.owner_a)
        self.assertEqual(empty_res.metrics["monthly_revenue"], 0.0)
        self.assertEqual(empty_res.recent_payments, [])

        # Add Gym A recorded payments (4000 + 5000 = 9000), an out-of-period payment, and Gym B (7000).
        out_of_period = self.month_start - timedelta(days=5)
        self.db.add_all(
            [
                Payment(
                    gym_id=self.gym_a.id,
                    member_id=self.member_a1.id,
                    recorded_by=self.owner_a.id,
                    amount=Decimal("4000.00"),
                    paid_on=self.current,
                    period_start=self.month_start,
                    period_end=self.current + timedelta(days=29),
                ),
                Payment(
                    gym_id=self.gym_a.id,
                    member_id=self.member_a2.id,
                    recorded_by=self.owner_a.id,
                    amount=Decimal("5000.00"),
                    paid_on=self.current,
                    period_start=self.month_start,
                    period_end=self.current + timedelta(days=29),
                ),
                Payment(
                    gym_id=self.gym_a.id,
                    member_id=self.member_a1.id,
                    recorded_by=self.owner_a.id,
                    amount=Decimal("1000.00"),
                    paid_on=out_of_period,
                    period_start=out_of_period,
                    period_end=out_of_period + timedelta(days=29),
                ),
                Payment(
                    gym_id=self.gym_b.id,
                    member_id=self.member_b.id,
                    recorded_by=self.owner_a.id,
                    amount=Decimal("7000.00"),
                    paid_on=self.current,
                    period_start=self.month_start,
                    period_end=self.current + timedelta(days=29),
                ),
            ]
        )
        self.db.commit()

        self.assertEqual(
            owner_revenue(self.db, self.owner_a, self.month_start, self.current),
            Decimal("9000.00"),
        )
        res = summary(self.db, self.owner_a)
        self.assertEqual(res.metrics["monthly_revenue"], 9000.0)
        self.assertEqual(res.metrics["total_members"], 3)
        self.assertEqual(res.metrics["active_members"], 3)
        self.assertEqual(res.metrics["unpaid_members"], 1)
        self.assertEqual(res.metrics["expired_members"], 1)
        self.assertIsNone(res.member_profile)
        self.assertEqual(len(res.revenue_history), 6)
        self.assertEqual(len(res.recent_payments), 3)
        self.assertTrue(all(p.member_id != self.member_b.id for p in res.recent_payments))

    def test_coach_and_member_dashboards_hide_owner_revenue(self):
        self.db.add(
            Payment(
                gym_id=self.gym_a.id,
                member_id=self.member_a1.id,
                recorded_by=self.owner_a.id,
                amount=Decimal("9000.00"),
                paid_on=self.current,
                period_start=self.month_start,
                period_end=self.current + timedelta(days=29),
            )
        )
        self.db.add(
            Attendance(
                member_id=self.member_a1.id, gym_id=self.gym_a.id, visit_date=self.current
            )
        )
        self.db.add(
            ScheduleRequest(
                member_id=self.member_a1.id,
                coach_id=self.coach_a1.id,
                gym_id=self.gym_a.id,
                goal="Hypertrophy",
                days_per_week=4,
            )
        )
        wp = WorkoutPlan(
            gym_id=self.gym_a.id,
            coach_id=self.coach_a1.id,
            member_id=self.member_a1.id,
            title="Upper Body",
            scheduled_date=self.current,
        )
        self.db.add(wp)
        self.db.flush()
        self.db.add(
            WorkoutSession(
                workout_plan_id=wp.id,
                member_id=self.member_a1.id,
                session_date=self.current,
                completed_at=now(),
            )
        )
        self.db.commit()

        coach_res = summary(self.db, self.coach_a1)
        self.assertNotIn("monthly_revenue", coach_res.metrics)
        self.assertEqual(coach_res.metrics["active_members"], 2)
        self.assertEqual(coach_res.metrics["pending_requests"], 1)
        self.assertEqual(coach_res.metrics["completed_workouts"], 1)
        self.assertEqual(coach_res.revenue_history, [])
        self.assertEqual(coach_res.recent_payments, [])
        self.assertEqual(len(coach_res.weekly_attendance), 7)
        self.assertEqual(len(coach_res.recent_members), 2)

        member_res = summary(self.db, self.member_a1)
        self.assertNotIn("monthly_revenue", member_res.metrics)
        self.assertEqual(member_res.metrics["monthly_visits"], 1)
        self.assertEqual(member_res.metrics["completed_workouts"], 1)
        self.assertEqual(member_res.metrics["streak"], 1)
        self.assertEqual(member_res.revenue_history, [])
        self.assertEqual(member_res.recent_payments, [])
        self.assertIsNotNone(member_res.member_profile)
        self.assertEqual(len(member_res.upcoming_workouts), 1)

    def test_coach_query_budget_constant_on_roster_growth(self):
        _, q_small = _count_queries(self.engine, lambda: summary(self.db, self.coach_a1))

        for idx in range(30):
            m = User(
                gym_id=self.gym_a.id,
                name=f"Scale Member {idx}",
                email=f"scale{idx}@example.com",
                password_hash="x",
                role="member",
            )
            self.db.add(m)
            self.db.flush()
            self.db.add(
                MemberProfile(
                    user_id=m.id,
                    coach_id=self.coach_a1.id,
                    membership_plan_id=self.plan_a.id,
                    age=24,
                    height_cm=172,
                    weight_kg=68,
                    target_weight_kg=66,
                    fitness_goal="Endurance",
                    renewal_date=self.current + timedelta(days=20),
                )
            )
        self.db.commit()

        res_large, q_large = _count_queries(
            self.engine, lambda: summary(self.db, self.coach_a1)
        )
        self.assertEqual(res_large.metrics["active_members"], 32)
        self.assertEqual(q_small, q_large)

    def test_http_endpoints_return_200_for_all_roles(self):
        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        client = TestClient(app)
        for actor in (self.owner_a, self.coach_a1, self.member_a1):
            app.dependency_overrides[gym_user] = lambda a=actor: a
            for path in ("/api/v1/dashboard", "/api/v1/dashboard/summary"):
                resp = client.get(path)
                self.assertEqual(resp.status_code, 200, resp.text)
                body = resp.json()
                self.assertIn("metrics", body)
                self.assertIn("weekly_attendance", body)
                self.assertIn("revenue_history", body)
                self.assertIn("recent_payments", body)
                self.assertIn("recent_members", body)
                self.assertIn("upcoming_workouts", body)


    def test_billing_history_uses_search_dates_and_receipt_identity(self):
        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[gym_user] = lambda: self.owner_a
        client = TestClient(app)
        payload = {
            "member_id": self.member_a1.id,
            "period_start": self.current.isoformat(),
            "period_end": self.current.isoformat(),
            "reference": "Front desk reference",
        }
        payment = client.post("/api/v1/payments", json=payload)
        self.assertEqual(payment.status_code, 201, payment.text)
        receipt = payment.json()["receipt_number"]
        history = client.get("/api/v1/payments", params={"search": receipt})
        self.assertEqual(history.json()["items"][0]["member_name"], self.member_a1.name)
        self.assertEqual(client.get("/api/v1/payments", params={"search": "no match"}).json()["total"], 0)
        past = self.current - timedelta(days=1)
        self.assertEqual(client.get("/api/v1/payments", params={"to_date": past}).json()["total"], 0)
        self.assertEqual(
            client.post("/api/v1/payments", json={**payload, "member_id": self.member_b.id}).status_code,
            404,
        )

    def test_historical_measurements_refresh_profile_and_share_bmi_precision(self):
        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[gym_user] = lambda: self.owner_a
        self.member_a1.joined_on = self.current - timedelta(days=10)
        self.db.commit()
        client = TestClient(app)
        path = f"/api/v1/progress/{self.member_a1.id}"
        older = self.current - timedelta(days=2)
        first = client.post(path, json={"recorded_on": older.isoformat(), "weight_kg": 71, "height_cm": 172})
        self.assertEqual(first.status_code, 201, first.text)
        latest = client.post(path, json={"recorded_on": self.current.isoformat(), "weight_kg": 72, "height_cm": 172})
        self.assertEqual(latest.status_code, 201, latest.text)
        original = first.json()
        edited = client.patch(f"{path}/{original['id']}", json={
            "recorded_on": older.isoformat(), "weight_kg": 73, "height_cm": 172,
        })
        self.assertEqual(edited.status_code, 200, edited.text)
        member = client.get(f"/api/v1/members/{self.member_a1.id}").json()
        self.assertEqual(member["weight_kg"], 72)
        self.assertEqual(member["bmi"], client.get(path).json()[-1]["bmi"])
        self.assertEqual(client.delete(f"{path}/{latest.json()['id']}").status_code, 200)
        self.assertEqual(client.get(f"/api/v1/members/{self.member_a1.id}").json()["weight_kg"], 73)


if __name__ == "__main__":
    unittest.main()
