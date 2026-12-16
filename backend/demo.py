"""Run the Sprint 1 API with sample accounts in a disposable local database."""

import argparse
import os
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory


def seed_workspace():
    from sqlalchemy.orm import Session

    from backend.database import get_engine
    from backend.models import (
        CoachProfile,
        Gym,
        GymApplication,
        GymSubscription,
        MemberProfile,
        MembershipPlan,
        PlatformPlan,
        User,
    )
    from backend.security import hash_password
    from backend.time import today

    password_hash = hash_password("SpotterXDemo123")
    with Session(get_engine()) as db:
        platform_plan = db.query(PlatformPlan).filter_by(slug="free").one()
        gym = Gym(name="Sample Strength Studio", address="Colombo")
        db.add(gym)
        db.flush()

        def account(name, email, role):
            return User(
                name=name,
                email=email,
                role=role,
                gym_id=None if role == "platform_admin" else gym.id,
                password_hash=password_hash,
            )

        owner = account("Sample Owner", "owner@example.com", "owner")
        coach = account("Sample Coach", "coach@example.com", "coach")
        member = account("Sample Member", "member@example.com", "member")
        admin = account("Sample Admin", "admin@example.com", "platform_admin")
        plan = MembershipPlan(gym_id=gym.id, name="Monthly", price=4900)
        db.add_all([owner, coach, member, admin, plan])
        db.flush()

        db.add_all([
            GymApplication(
                gym_id=gym.id,
                owner_id=owner.id,
                requested_plan_id=platform_plan.id,
                legal_name=gym.name,
                business_email=owner.email,
                city="Colombo",
                status="verified",
            ),
            GymSubscription(
                gym_id=gym.id,
                plan_id=platform_plan.id,
                member_limit=platform_plan.member_limit,
                coach_limit=platform_plan.coach_limit,
                status="active",
            ),
            CoachProfile(user_id=coach.id, specialty="Strength and conditioning"),
            MemberProfile(
                user_id=member.id,
                coach_id=coach.id,
                membership_plan_id=plan.id,
                age=25,
                height_cm=172,
                weight_kg=72,
                target_weight_kg=70,
                fitness_goal="Improve fitness",
                renewal_date=today(),
            ),
        ])
        db.commit()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()

    with TemporaryDirectory(prefix="spotterx-demo-") as directory:
        workspace = Path(directory)
        # Set these before importing the app so demo writes stay in the temporary DB.
        os.environ.update(
            SPOTTERX_ENV_FILE=os.devnull,
            APP_ENV="development",
            ALLOW_SQLITE="1",
            DATABASE_URL=f"sqlite:///{workspace / 'demo.sqlite3'}",
            JWT_SECRET=secrets.token_urlsafe(48),
            STORAGE_DRIVER="local",
            LOCAL_STORAGE_PATH=str(workspace / "storage"),
            CORS_ORIGINS=(
                "http://localhost:4200,"
                "http://127.0.0.1:4200,"
                "http://localhost:4300,"
                "http://127.0.0.1:4300,"
                "http://localhost:8000,"
                "http://127.0.0.1:8000,"
                "http://localhost:8001,"
                "http://127.0.0.1:8001"
            ),
        )

        import uvicorn

        from backend.bootstrap import initialize_database
        from backend.main import app

        initialize_database()
        seed_workspace()
        uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
