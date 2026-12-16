"""Seed the two-branch Member 06 QA matrix into a fresh loopback test database."""

import os
from datetime import timedelta

from sqlalchemy import inspect
from sqlalchemy.orm import Session

from backend.bootstrap import initialize_database
from backend.database import get_engine
from backend.demo import seed_workspace
from backend.models import (
    CoachProfile, FitnessProgress, Gym, GymApplication, GymSubscription,
    MemberProfile, MembershipPlan, Notification, User,
)
from backend.time import today


def main():
    engine = get_engine()
    if (os.environ.get("APP_ENV") != "testing" or engine.url.host != "127.0.0.1"
            or engine.url.port != 55486 or inspect(engine).get_table_names()):
        raise SystemExit("Use a fresh QA database on 127.0.0.1 port 55486 in testing mode.")
    initialize_database()
    seed_workspace()
    with Session(engine) as db:
        member = db.query(User).filter_by(role="member").one()
        owner = db.query(User).filter_by(role="owner").one()
        gym = Gym(name="QA second branch", address="Kandy")
        db.add(gym)
        db.flush()
        db.add_all([
            GymApplication(gym_id=gym.id, owner_id=owner.id, requested_plan_id=1,
                           legal_name=gym.name, business_email=owner.email, city="Kandy",
                           status="verified"),
            GymSubscription(gym_id=gym.id, plan_id=1, status="active"),
        ])
        coach = User(name="Branch B Coach", email="coachb@example.com", role="coach",
                     gym_id=gym.id, password_hash=member.password_hash)
        second = User(name="Branch B Member", email="memberb@example.com", role="member",
                      gym_id=gym.id, password_hash=member.password_hash)
        plan = MembershipPlan(gym_id=gym.id, name="Monthly", price=4900)
        db.add_all([second, coach, plan])
        db.flush()
        db.add_all([
            CoachProfile(user_id=coach.id),
            MemberProfile(user_id=second.id, coach_id=coach.id, membership_plan_id=plan.id,
                          age=30, height_cm=180, weight_kg=80, target_weight_kg=75,
                          fitness_goal="Build muscle", renewal_date=today()),
            FitnessProgress(member_id=member.id, recorded_on=today() - timedelta(days=2),
                            weight_kg=72, height_cm=172, notes="QA historical note"),
            Notification(user_id=member.id, title="QA local", message="Fixture"),
        ])
        db.commit()


if __name__ == "__main__":
    main()
