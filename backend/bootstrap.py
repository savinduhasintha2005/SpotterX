"""Initialize tables and default platform plans for a new SpotterX database."""

import argparse
import getpass
import os

from sqlalchemy.orm import Session

from backend.database import Base, get_engine
from backend.models import PlatformPlan, User
from backend.schemas.AuthenticationSchema import OwnerRegister
from backend.security import hash_password
from backend.services.PlatformService import audit

DEFAULT_PLANS = [
    ("free", "Free", 0, 100, 2, "A starting point for a small gym.", 0),
    ("starter", "Starter", 4900, 250, 5, "Everyday tools for a growing gym.", 1),
    (
        "growth",
        "Growth",
        9900,
        1000,
        15,
        "More room for your community and coaching team.",
        2,
    ),
    (
        "pro",
        "Pro",
        19900,
        5000,
        50,
        "Higher limits for established fitness communities.",
        3,
    ),
]


def ensure_plans(db):
    for slug, name, price, members, coaches, description, order in DEFAULT_PLANS:
        if db.query(PlatformPlan).filter(PlatformPlan.slug == slug).first() is None:
            db.add(
                PlatformPlan(
                    slug=slug,
                    name=name,
                    price=price,
                    duration_days=30,
                    member_limit=members,
                    coach_limit=coaches,
                    description=description,
                    features=[
                        "Owner, coach and member workspaces",
                        "Workout and fitness tracking",
                        "Member billing and attendance",
                        "Private gym data and reports",
                    ],
                    sort_order=order,
                )
            )
    db.flush()

def initialize_database():
    engine = get_engine()
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        ensure_plans(db)
        db.commit()


def bootstrap_admin(email, name, password):
    form = OwnerRegister(email=email, name=name, password=password)
    with Session(get_engine()) as db:
        ensure_plans(db)
        existing = db.query(User).filter(User.email == str(form.email).lower()).first()
        if existing:
            if existing.role != "platform_admin":
                raise RuntimeError(
                    "This email is already used by a gym account; no role was changed."
                )
            db.commit()
            print(
                "Platform plans are ready; existing administrator credentials were preserved."
            )
            return
        admin = User(
            name=form.name,
            email=str(form.email).lower(),
            role="platform_admin",
            password_hash=hash_password(form.password),
            gym_id=None,
        )
        db.add(admin)
        db.flush()
        audit(
            db,
            admin.id,
            "administrator.bootstrapped",
            "Administrator created through the server bootstrap command.",
        )
        db.commit()
        print(
            "Platform administrator created. No gym, receipt or operational sample data was added."
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--email", help="Also create the platform administrator.")
    parser.add_argument("--name", default="Platform Administrator")
    args = parser.parse_args()
    initialize_database()
    if args.email:
        password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD") or getpass.getpass(
            "Administrator password (12+ characters): "
        )
        bootstrap_admin(args.email, args.name, password)
