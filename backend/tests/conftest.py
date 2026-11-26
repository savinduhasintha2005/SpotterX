"""API tests always use an isolated database; never the root .env database."""

import os
import uuid
import pytest
from datetime import timedelta
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

os.environ["SPOTTERX_ENV_FILE"] = "/dev/null"
os.environ["APP_ENV"] = "testing"
from Backend.database import Base, get_db
from Backend.main import app
from Backend.models import (
    Gym,
    User,
    CoachProfile,
    MemberProfile,
    MembershipPlan,
    FitnessProgress,
    PlatformPlan,
    GymSubscription,
    GymApplication,
)
from Backend.security import hash_password, create_token
from Backend.time import today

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


@pytest.fixture(scope="session")
def password_hash():
    return hash_password("StudyPassword1234")


@pytest.fixture
def engine(tmp_path):
    engine = create_engine(
        "sqlite:///" + str(tmp_path / "test.sqlite"),
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def foreign_keys(connection, record):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def client(engine):
    with Session(engine) as db:
        ensure_plans(db)
        db.commit()

    def test_session():
        with Session(engine, autoflush=False) as db:
            yield db

    app.dependency_overrides[get_db] = test_session
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
def sample(engine, password_hash, client):
    with Session(engine) as db:
        gym_a = Gym(name="Gym A", address="Colombo")
        gym_b = Gym(name="Gym B", address="Galle")
        db.add_all([gym_a, gym_b])
        db.flush()
        plan_a = MembershipPlan(gym_id=gym_a.id, name="Monthly", price=4990)
        plan_b = MembershipPlan(gym_id=gym_b.id, name="Monthly", price=5990)
        db.add_all([plan_a, plan_b])
        db.flush()
        definitions = [
            ("owner", gym_a),
            ("other_owner", gym_b),
            ("coach", gym_a),
            ("unassigned_coach", gym_a),
            ("other_coach", gym_b),
            ("member", gym_a),
            ("unassigned_member", gym_a),
            ("other_member", gym_b),
        ]
        users = {}
        for key, gym in definitions:
            role = (
                "owner" if "owner" in key else "coach" if "coach" in key else "member"
            )
            user = User(
                name=key.replace("_", " ").title(),
                email=key + "@example.com",
                role=role,
                gym_id=gym.id,
                password_hash=password_hash,
                joined_on=today() - timedelta(days=60),
            )
            db.add(user)
            db.flush()
            users[key] = user
            if role == "coach":
                db.add(CoachProfile(user_id=user.id))
        for key, coach_key, plan in [
            ("member", "coach", plan_a),
            ("unassigned_member", "unassigned_coach", plan_a),
            ("other_member", "other_coach", plan_b),
        ]:
            user = users[key]
            db.add(
                MemberProfile(
                    user_id=user.id,
                    coach_id=users[coach_key].id,
                    membership_plan_id=plan.id,
                    age=25,
                    height_cm=175,
                    weight_kg=75,
                    target_weight_kg=70,
                    fitness_goal="Improve fitness",
                    renewal_date=today() + timedelta(days=15),
                )
            )
            db.add(
                FitnessProgress(
                    member_id=user.id,
                    recorded_on=today() - timedelta(days=7),
                    weight_kg=75,
                    height_cm=175,
                )
            )
        platform_plan = db.query(PlatformPlan).filter(PlatformPlan.slug == "free").one()
        for gym, owner_key in [(gym_a, "owner"), (gym_b, "other_owner")]:
            db.add(
                GymApplication(
                    gym_id=gym.id,
                    owner_id=users[owner_key].id,
                    requested_plan_id=platform_plan.id,
                    legal_name=gym.name,
                    business_email=users[owner_key].email,
                    city="Colombo",
                    status="verified",
                )
            )
            db.add(
                GymSubscription(
                    gym_id=gym.id,
                    plan_id=platform_plan.id,
                    status="active",
                    member_limit=100,
                    coach_limit=2,
                )
            )
        admin = User(
            name="Platform Admin",
            email="admin@example.com",
            role="platform_admin",
            password_hash=password_hash,
        )
        db.add(admin)
        users["admin"] = admin
        db.commit()
        result = {
            key: {
                "id": user.id,
                "name": user.name,
                "headers": {"Authorization": "Bearer " + create_token(user)},
            }
            for key, user in users.items()
        }
        result["platform_plan_id"] = platform_plan.id
        result["gym_id"] = gym_a.id
        result["plan_id"] = plan_a.id
        result["other_plan_id"] = plan_b.id
        return result


@pytest.fixture
def workspace(tmp_path, password_hash):
    engine = create_engine(
        "sqlite:///" + str(tmp_path / "portals.sqlite"),
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def foreign_keys(connection, record):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    data = {}
    with Session(engine) as db:
        plan = PlatformPlan(slug="free", name="Free", price=0, coach_limit=10)
        db.add(plan)
        db.flush()
        data["platform_plan_id"] = plan.id
        for suffix in ("a", "b"):
            gym = Gym(name="Branch " + suffix.upper(), address="Colombo")
            db.add(gym)
            db.flush()
            data["gym_" + suffix] = gym.id
            membership = MembershipPlan(gym_id=gym.id, name="Monthly", price=5000)
            db.add(membership)
            for role in ("owner", "coach", "member"):
                key = role + "_" + suffix
                user = User(
                    name=key,
                    email=key + "@example.com",
                    role=role,
                    gym_id=gym.id,
                    password_hash=password_hash,
                )
                db.add(user)
                db.flush()
                data[key] = user.id
                data[key + "_headers"] = {
                    "Authorization": "Bearer " + create_token(user)
                }
                if role == "coach":
                    db.add(CoachProfile(user_id=user.id, specialty="Strength"))
            db.add(
                MemberProfile(
                    user_id=data["member_" + suffix],
                    coach_id=data["coach_" + suffix],
                    membership_plan_id=membership.id,
                    age=25,
                    height_cm=175,
                    weight_kg=75,
                    target_weight_kg=70,
                    fitness_goal="Build muscle",
                    renewal_date=today() + timedelta(days=30),
                )
            )
            db.add(
                GymApplication(
                    gym_id=gym.id,
                    owner_id=data["owner_" + suffix],
                    requested_plan_id=plan.id,
                    legal_name=gym.name,
                    business_email="owner_" + suffix + "@example.com",
                    city="Colombo",
                    status="verified",
                )
            )
            db.add(
                GymSubscription(
                    gym_id=gym.id,
                    plan_id=plan.id,
                    status="active",
                    coach_limit=10,
                )
            )
            db.flush()
            data["membership_" + suffix] = membership.id
        data["coach"] = {"id": data["coach_a"]}
        data["plan_id"] = data["membership_a"]
        data["member"] = {"id": data["member_a"], "headers": data["member_a_headers"]}
        data["owner"] = {"id": data["owner_a"], "headers": data["owner_a_headers"]}
        db.commit()

    def session():
        with Session(engine, autoflush=False) as db:
            yield db

    app.dependency_overrides[get_db] = session
    try:
        with TestClient(app) as client:
            yield client, engine, data
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


@pytest.fixture
def postgres_engine():
    url = os.getenv("SPOTTERX_TEST_POSTGRES_URL")
    if not url:
        pytest.skip(
            "Set SPOTTERX_TEST_POSTGRES_URL for the PostgreSQL concurrency checks."
        )
    from sqlalchemy.engine import make_url

    if make_url(url).host not in ("127.0.0.1", "localhost"):
        pytest.fail("PostgreSQL tests require a local database.")
    base_engine = create_engine(url)
    schema = "sx_test_" + uuid.uuid4().hex
    with base_engine.begin() as connection:
        connection.execute(text('CREATE SCHEMA "' + schema + '"'))
    isolated = base_engine.execution_options(schema_translate_map={None: schema})
    Base.metadata.create_all(isolated)
    yield isolated
    with base_engine.begin() as connection:
        connection.execute(text('DROP SCHEMA "' + schema + '" CASCADE'))
    base_engine.dispose()


@pytest.fixture(autouse=True)
def private_test_storage(monkeypatch, tmp_path):
    monkeypatch.setenv("STORAGE_DRIVER", "local")
    monkeypatch.setenv("LOCAL_STORAGE_PATH", str(tmp_path / "receipts"))
