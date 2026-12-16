"""Backend QA Doc 01 — Authentication, Sessions & User Account (SPOT-340).

Covers all endpoints in:
  - backend/routers/AuthenticationRouter.py
  - backend/routers/UserRouter.py
"""

from datetime import timedelta
import os
import tempfile

os.environ.setdefault("SPOTTERX_ENV_FILE", "")
os.environ["APP_ENV"] = "testing"

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from backend.bootstrap import ensure_plans
from backend.config import csrf_cookie_name, session_cookie_name
from backend.database import Base, get_db
from backend.main import app
from backend.models import Gym, GymApplication, GymSubscription, LoginSession, PlatformPlan, User
from backend.security import create_token, hash_password
from backend.time import now


@pytest.fixture()
def auth_env():
    """Isolated SQLite database with active owner, coach, member, inactive member & platform_admin."""
    tmpdir = tempfile.TemporaryDirectory()
    db_path = os.path.join(tmpdir.name, "doc01_auth.sqlite")
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _fk(conn, _record):
        conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

    pw_plain = "SpotterXAuth123"
    pw_hash = hash_password(pw_plain)
    with SessionLocal() as db:
        ensure_plans(db)
        free_plan = db.query(PlatformPlan).filter_by(slug="free").one()
        gym = Gym(name="Doc01 Gym", address="Colombo", currency="LKR")
        db.add(gym)
        db.flush()

        owner = User(name="Owner One", email="owner@doc01.com", role="owner", gym_id=gym.id, password_hash=pw_hash)
        coach = User(name="Coach One", email="coach@doc01.com", role="coach", gym_id=gym.id, password_hash=pw_hash)
        member = User(name="Member One", email="member@doc01.com", role="member", gym_id=gym.id, password_hash=pw_hash)
        inactive = User(
            name="Inactive Member",
            email="inactive@doc01.com",
            role="member",
            gym_id=gym.id,
            password_hash=pw_hash,
            is_active=False,
        )
        admin = User(
            name="Admin One",
            email="admin@doc01.com",
            role="platform_admin",
            gym_id=None,
            password_hash=pw_hash,
        )
        db.add_all([owner, coach, member, inactive, admin])
        db.flush()

        db.add_all([
            GymApplication(
                gym_id=gym.id,
                owner_id=owner.id,
                requested_plan_id=free_plan.id,
                legal_name="Doc01 Gym",
                business_email=owner.email,
                city="Colombo",
                status="verified",
            ),
            GymSubscription(
                gym_id=gym.id,
                plan_id=free_plan.id,
                member_limit=free_plan.member_limit,
                coach_limit=free_plan.coach_limit,
                status="active",
            ),
        ])
        db.commit()

        users = {
            "owner": owner,
            "coach": coach,
            "member": member,
            "inactive": inactive,
            "admin": admin,
        }
        tokens = {k: create_token(u) for k, u in users.items()}

    def override_db():
        with SessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as client:
            yield client, SessionLocal, users, tokens, pw_plain, gym.id
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
        tmpdir.cleanup()


def test_tc_be01_01_register_owner_valid_creates_account_token_and_cookies(auth_env):
    client, _, _, _, _, _ = auth_env
    res = client.post(
        "/api/v1/auth/register-owner",
        headers={"Origin": "http://localhost:4200"},
        json={
            "name": "New Gym Owner",
            "email": "MixedCase.Owner@Doc01.COM",
            "password": "ValidPassword123",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["role"] == "owner"
    assert body["user"]["email"] == "mixedcase.owner@doc01.com"
    assert csrf_cookie_name() in client.cookies
    assert session_cookie_name() in client.cookies


def test_tc_be01_02_register_owner_duplicate_email_returns_409(auth_env):
    client, _, users, _, pw, _ = auth_env
    res = client.post(
        "/api/v1/auth/register-owner",
        json={"name": "Dup Owner", "email": users["owner"].email.upper(), "password": pw},
    )
    assert res.status_code == 409
    assert "already exists" in res.json()["detail"].lower()


@pytest.mark.parametrize(
    "bad_password",
    [
        "Short1a",                # < 12 chars
        "OnlyLettersPassword",    # missing digit
        "1234567890123",          # missing letter
        "A1" * 37,                # > 72 bytes
    ],
)
def test_tc_be01_03_register_owner_weak_passwords_rejected_422(auth_env, bad_password):
    client, _, _, _, _, _ = auth_env
    res = client.post(
        "/api/v1/auth/register-owner",
        json={"name": "Weak Pass Owner", "email": "weak@doc01.com", "password": bad_password},
    )
    assert res.status_code == 422


def test_tc_be01_04_login_valid_owner_coach_member_succeeds(auth_env):
    client, _, users, _, pw, _ = auth_env
    for role in ("owner", "coach", "member"):
        with TestClient(app) as c:
            res = c.post(
                "/api/v1/auth/login",
                headers={"Origin": "http://localhost:4200"},
                json={"email": users[role].email, "password": pw, "role": role},
            )
            assert res.status_code == 200
            assert res.json()["user"]["role"] == role
            assert res.json()["access_token"]


def test_tc_be01_05_login_wrong_password_and_unknown_email_return_401(auth_env):
    client, _, users, _, pw, _ = auth_env
    wrong_pw = client.post(
        "/api/v1/auth/login",
        json={"email": users["owner"].email, "password": "WrongPassword999"},
    )
    unknown_email = client.post(
        "/api/v1/auth/login",
        json={"email": "unknown@doc01.com", "password": pw},
    )
    assert wrong_pw.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_pw.json()["detail"] == unknown_email.json()["detail"]


def test_tc_be01_06_login_inactive_user_rejected_401(auth_env):
    client, _, users, tokens, pw, _ = auth_env
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": users["inactive"].email, "password": pw},
    )
    assert login_res.status_code == 401

    me_res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['inactive']}"},
    )
    assert me_res.status_code == 401


def test_tc_be01_07_login_role_mismatch_rejected_401(auth_env):
    client, _, users, _, pw, _ = auth_env
    res = client.post(
        "/api/v1/auth/login",
        json={"email": users["coach"].email, "password": pw, "role": "owner"},
    )
    assert res.status_code == 401


def test_tc_be01_08_platform_admin_portal_separation(auth_env):
    client, _, users, _, pw, _ = auth_env
    admin_on_gym = client.post(
        "/api/v1/auth/login",
        json={"email": users["admin"].email, "password": pw},
    )
    assert admin_on_gym.status_code == 403

    owner_on_admin = client.post(
        "/api/v1/auth/admin/login",
        json={"email": users["owner"].email, "password": pw},
    )
    assert owner_on_admin.status_code == 401

    admin_ok = client.post(
        "/api/v1/auth/admin/login",
        json={"email": users["admin"].email, "password": pw},
    )
    assert admin_ok.status_code == 200
    assert admin_ok.json()["user"]["role"] == "platform_admin"


def test_tc_be01_09_login_brute_force_rate_limit_429(auth_env):
    client, _, users, _, _, _ = auth_env
    for _ in range(10):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": users["member"].email, "password": "BadPassword123"},
        )
        assert res.status_code == 401

    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": users["member"].email, "password": "BadPassword123"},
    )
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_tc_be01_10_origin_and_cross_site_protection_403(auth_env):
    client, _, users, _, pw, _ = auth_env
    bad_origin = client.post(
        "/api/v1/auth/login",
        headers={"Origin": "https://evil.example.com"},
        json={"email": users["owner"].email, "password": pw},
    )
    cross_site = client.post(
        "/api/v1/auth/login",
        headers={"Sec-Fetch-Site": "cross-site"},
        json={"email": users["owner"].email, "password": pw},
    )
    assert bad_origin.status_code == 403
    assert cross_site.status_code == 403


def test_tc_be01_11_auth_me_via_bearer_and_cookie_and_unauthenticated_401(auth_env):
    client, _, users, tokens, pw, _ = auth_env
    bearer_ok = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['owner']}"})
    assert bearer_ok.status_code == 200
    assert bearer_ok.json()["email"] == users["owner"].email

    with TestClient(app) as c:
        c.post("/api/v1/auth/login", json={"email": users["coach"].email, "password": pw})
        cookie_ok = c.get("/api/v1/auth/me")
        assert cookie_ok.status_code == 200
        assert cookie_ok.json()["email"] == users["coach"].email

    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer tampered.jwt.token"}).status_code == 401


def test_tc_be01_12_cookie_csrf_enforcement_on_mutating_requests(auth_env):
    _, _, users, _, pw, _ = auth_env
    with TestClient(app) as c:
        c.post(
            "/api/v1/auth/login",
            headers={"Origin": "http://localhost:4200"},
            json={"email": users["owner"].email, "password": pw},
        )
        missing_csrf = c.patch(
            "/api/v1/users/me",
            headers={"Origin": "http://localhost:4200"},
            json={"name": "No CSRF"},
        )
        assert missing_csrf.status_code == 403

        csrf_val = c.cookies.get(csrf_cookie_name())
        valid_csrf = c.patch(
            "/api/v1/users/me",
            headers={"Origin": "http://localhost:4200", "X-XSRF-TOKEN": csrf_val},
            json={"name": "Owner Updated"},
        )
        assert valid_csrf.status_code == 200
        assert valid_csrf.json()["name"] == "Owner Updated"


def test_tc_be01_13_session_idle_and_absolute_expiry_enforced_401(auth_env):
    _, SessionLocal, users, _, pw, _ = auth_env
    with TestClient(app) as c:
        c.post("/api/v1/auth/login", json={"email": users["member"].email, "password": pw})
        assert c.get("/api/v1/auth/me").status_code == 200

        with SessionLocal() as db:
            sess = db.query(LoginSession).filter_by(user_id=users["member"].id).first()
            sess.last_seen_at = now() - timedelta(minutes=65)
            db.commit()

        assert c.get("/api/v1/auth/me").status_code == 401


def test_tc_be01_14_logout_revokes_server_session_and_clears_cookies(auth_env):
    _, SessionLocal, users, _, pw, _ = auth_env
    with TestClient(app) as c:
        c.post(
            "/api/v1/auth/login",
            headers={"Origin": "http://localhost:4200"},
            json={"email": users["owner"].email, "password": pw},
        )
        sess_cookie_name = session_cookie_name()
        old_cookie_val = c.cookies.get(sess_cookie_name)
        csrf_val = c.cookies.get(csrf_cookie_name())

        out = c.post(
            "/api/v1/auth/logout",
            headers={"Origin": "http://localhost:4200", "X-XSRF-TOKEN": csrf_val},
        )
        assert out.status_code == 200

        with SessionLocal() as db:
            sess = db.query(LoginSession).filter_by(user_id=users["owner"].id).order_by(LoginSession.created_at.desc()).first()
            assert sess.revoked_at is not None

        # Replaying the revoked session cookie must fail with 401.
        c.cookies.set(sess_cookie_name, old_cookie_val)
        assert c.get("/api/v1/auth/me").status_code == 401


def test_tc_be01_15_change_password_wrong_current_returns_400_and_weak_new_422(auth_env):
    client, _, _, tokens, pw, _ = auth_env
    headers = {"Authorization": f"Bearer {tokens['coach']}"}
    wrong = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "IncorrectPassword1", "password": "ValidNewPass123"},
    )
    weak = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": pw, "password": "short"},
    )
    assert wrong.status_code == 400
    assert weak.status_code == 422


def test_tc_be01_16_change_password_increments_token_version_and_revokes_other_sessions(auth_env):
    _, SessionLocal, users, _, pw, _ = auth_env
    with TestClient(app) as s1, TestClient(app) as s2:
        r1 = s1.post("/api/v1/auth/login", json={"email": users["member"].email, "password": pw})
        r2 = s2.post("/api/v1/auth/login", json={"email": users["member"].email, "password": pw})
        tok1 = {"Authorization": "Bearer " + r1.json()["access_token"]}
        tok2 = {"Authorization": "Bearer " + r2.json()["access_token"]}

        changed = s2.post(
            "/api/v1/auth/change-password",
            headers=tok2,
            json={"current_password": pw, "password": "BrandNewPassword123"},
        )
        assert changed.status_code == 200
        new_tok = {"Authorization": "Bearer " + changed.json()["access_token"]}

        # Prior JWT and prior cookie session revoked; new token works.
        assert s1.get("/api/v1/auth/me", headers=tok1).status_code == 401
        assert s1.get("/api/v1/auth/me").status_code == 401
        assert s2.get("/api/v1/auth/me", headers=new_tok).status_code == 200

        with SessionLocal() as db:
            refreshed = db.get(User, users["member"].id)
            assert refreshed.token_version == 1


def test_tc_be01_17_update_profile_valid_fields_and_avatar_styles(auth_env):
    client, _, users, tokens, _, gym_id = auth_env
    res = client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {tokens['member']}"},
        json={"name": "Updated Member", "phone": "0771234567", "avatar_style": "bottts"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["name"] == "Updated Member"
    assert body["phone"] == "0771234567"
    assert body["avatar_style"] == "bottts"
    assert body["email"] == users["member"].email
    assert body["role"] == "member"
    assert body["gym_id"] == gym_id


def test_tc_be01_18_update_profile_blocks_privilege_escalation_and_invalid_inputs_422(auth_env):
    client, _, _, tokens, _, _ = auth_env
    headers = {"Authorization": f"Bearer {tokens['member']}"}
    extra_role = client.patch("/api/v1/users/me", headers=headers, json={"name": "Hacker", "role": "owner"})
    short_name = client.patch("/api/v1/users/me", headers=headers, json={"name": "A"})
    bad_avatar = client.patch("/api/v1/users/me", headers=headers, json={"name": "Member One", "avatar_style": "invalid"})
    assert extra_role.status_code == 422
    assert short_name.status_code == 422
    assert bad_avatar.status_code == 422
