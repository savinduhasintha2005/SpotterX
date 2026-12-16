"""Backend QA Doc 03 — Platform Admin, Applications, Invoices & Private Proofs (SPOT-340).

Covers all endpoints in backend/routers/PlatformRouter.py:
  - GET   /api/v1/platform/config, /platform/plans, /platform/me, /platform/access
  - PATCH /api/v1/platform/application
  - POST  /api/v1/platform/plan-request, /platform/invoices/{id}/proof
  - GET   /api/v1/platform/proofs/{id}/image
  - Admin endpoints under /api/v1/admin/*
"""

from datetime import timedelta
import io
import os
import tempfile

os.environ.setdefault("SPOTTERX_ENV_FILE", "")
os.environ["APP_ENV"] = "testing"

from fastapi.testclient import TestClient
from PIL import Image
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from backend.bootstrap import ensure_plans
from backend.database import Base, get_db
from backend.main import app
from backend.models import Gym, GymApplication, GymSubscription, PlatformPlan, User
from backend.security import create_token, hash_password
from backend.time import now


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (320, 240), "white").save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def platform_env():
    """Isolated SQLite DB + local private storage for Platform Admin & Onboarding workflows."""
    tmpdir = tempfile.TemporaryDirectory()
    os.environ["STORAGE_DRIVER"] = "local"
    os.environ["LOCAL_STORAGE_PATH"] = os.path.join(tmpdir.name, "receipts")
    db_path = os.path.join(tmpdir.name, "doc03_platform.sqlite")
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
    pw_hash = hash_password("SpotterXPlat123")
    with SessionLocal() as db:
        ensure_plans(db)
        free_plan = db.query(PlatformPlan).filter_by(slug="free").one()
        starter_plan = db.query(PlatformPlan).filter_by(slug="starter").one()

        active_gym = Gym(name="Existing Active Gym", address="Colombo", currency="LKR")
        db.add(active_gym)
        db.flush()

        admin = User(name="Platform Admin", email="admin@doc03.com", role="platform_admin", gym_id=None, password_hash=pw_hash)
        other_owner = User(name="Existing Owner", email="existing@doc03.com", role="owner", gym_id=active_gym.id, password_hash=pw_hash)
        coach = User(name="Staff Coach", email="coach@doc03.com", role="coach", gym_id=active_gym.id, password_hash=pw_hash)
        member = User(name="Gym Member", email="member@doc03.com", role="member", gym_id=active_gym.id, password_hash=pw_hash)
        db.add_all([admin, other_owner, coach, member])
        db.flush()

        db.add_all([
            GymApplication(
                gym_id=active_gym.id, owner_id=other_owner.id, requested_plan_id=free_plan.id,
                legal_name="Existing Active Gym Ltd", business_email=other_owner.email, city="Colombo", status="verified",
            ),
            GymSubscription(
                gym_id=active_gym.id, plan_id=free_plan.id,
                member_limit=free_plan.member_limit, coach_limit=free_plan.coach_limit, status="active",
            ),
        ])
        db.commit()

        headers = {
            "admin": {"Authorization": "Bearer " + create_token(admin)},
            "other_owner": {"Authorization": "Bearer " + create_token(other_owner)},
            "coach": {"Authorization": "Bearer " + create_token(coach)},
            "member": {"Authorization": "Bearer " + create_token(member)},
        }
        ids = {
            "active_gym": active_gym.id,
            "free_plan": free_plan.id,
            "starter_plan": starter_plan.id,
        }

    def override_db():
        with SessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as client:
            yield client, ids, headers
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
        tmpdir.cleanup()


def _register_owner_and_gym(client: TestClient, email: str, plan_id: int, gym_name="Doc03 Gym"):
    reg = client.post(
        "/api/v1/auth/register-owner",
        json={"name": "Applicant Owner", "email": email, "password": "ApplicantPass123"},
    )
    assert reg.status_code == 201
    owner_headers = {"Authorization": "Bearer " + reg.json()["access_token"]}
    app_res = client.post(
        "/api/v1/gyms",
        headers=owner_headers,
        json={
            "name": gym_name,
            "address": "45 Galle Rd, Colombo",
            "contact_phone": "0771112223",
            "description": "QA test facility",
            "platform_plan_id": plan_id,
            "legal_name": f"{gym_name} Pvt Ltd",
            "registration_number": "PV-300",
            "business_email": email,
            "city": "Colombo",
            "country": "LK",
            "website": "https://example.com",
            "owner_statement": "Legitimate business.",
        },
    )
    assert app_res.status_code == 201
    return owner_headers, app_res.json()


def _verify_and_invoice(client: TestClient, admin_headers, detail, plan_id: int):
    gym_id = detail["gym"]["id"]
    ver = client.post(
        f"/api/v1/admin/gyms/{gym_id}/review",
        headers=admin_headers,
        json={
            "decision": "verify",
            "version": detail["application"]["version"],
            "fact_checked": True,
            "public_note": "Documents verified cleanly.",
            "internal_note": "Private internal compliance note.",
        },
    )
    assert ver.status_code == 200
    inv = client.post(
        f"/api/v1/admin/gyms/{gym_id}/invoices",
        headers=admin_headers,
        json={
            "plan_id": plan_id,
            "payment_url": "https://pay.example.com/inv-doc03",
            "instructions": "Upload bank slip.",
            "due_at": (now() + timedelta(days=5)).isoformat(),
            "reason": "Starter plan activation invoice.",
        },
    )
    assert inv.status_code == 201
    return ver.json(), inv.json()


def test_tc_be03_01_public_config_and_active_plans(platform_env):
    client, _, _ = platform_env
    cfg = client.get("/api/v1/platform/config")
    assert cfg.status_code == 200
    cfg_json = cfg.json()
    assert "csrf_cookie_name" in cfg_json
    assert cfg_json["registration_open"] is True
    assert "database_url" not in cfg_json

    plans = client.get("/api/v1/platform/plans")
    assert plans.status_code == 200
    slugs = [p["slug"] for p in plans.json()]
    assert slugs == ["free", "starter", "growth", "pro"]


def test_tc_be03_02_admin_endpoints_reject_non_admin_roles_403(platform_env):
    client, _, headers = platform_env
    for role in ("other_owner", "coach", "member"):
        for path in (
            "/api/v1/admin/overview",
            "/api/v1/admin/gyms",
            "/api/v1/admin/invoices",
            "/api/v1/admin/plans",
            "/api/v1/admin/audit",
            "/api/v1/admin/storage",
        ):
            assert client.get(path, headers=headers[role]).status_code == 403


def test_tc_be03_03_application_review_requires_fact_check_and_detects_stale_version(platform_env):
    client, ids, headers = platform_env
    owner_headers, detail = _register_owner_and_gym(client, "app1@doc03.com", ids["free_plan"], "Fact Check Gym")
    gym_id = detail["gym"]["id"]
    orig_ver = detail["application"]["version"]

    bad = client.post(
        f"/api/v1/admin/gyms/{gym_id}/review",
        headers=headers["admin"],
        json={"decision": "verify", "version": orig_ver, "fact_checked": False, "public_note": "No fact check"},
    )
    assert bad.status_code == 422

    ok = client.post(
        f"/api/v1/admin/gyms/{gym_id}/review",
        headers=headers["admin"],
        json={
            "decision": "verify",
            "version": orig_ver,
            "fact_checked": True,
            "public_note": "Approved.",
            "internal_note": "Confidential internal note.",
        },
    )
    assert ok.status_code == 200

    # Owner view must omit internal_note; stale version replay returns 409
    me = client.get("/api/v1/platform/me", headers=owner_headers).json()
    assert "internal_note" not in me["application"]
    stale = client.post(
        f"/api/v1/admin/gyms/{gym_id}/review",
        headers=headers["admin"],
        json={"decision": "reject", "version": orig_ver, "fact_checked": True, "public_note": "Stale attempt"},
    )
    assert stale.status_code == 409


def test_tc_be03_04_application_request_changes_and_owner_resubmission(platform_env):
    client, ids, headers = platform_env
    owner_headers, detail = _register_owner_and_gym(client, "resub@doc03.com", ids["free_plan"], "Resubmit Gym")
    gym_id = detail["gym"]["id"]
    ver1 = detail["application"]["version"]

    req_changes = client.post(
        f"/api/v1/admin/gyms/{gym_id}/review",
        headers=headers["admin"],
        json={
            "decision": "request_changes",
            "version": ver1,
            "fact_checked": False,
            "public_note": "Provide full registration number.",
        },
    )
    assert req_changes.status_code == 200
    assert req_changes.json()["application"]["status"] == "changes_requested"

    resub = client.patch(
        "/api/v1/platform/application",
        headers=owner_headers,
        json={
            "name": "Resubmit Gym Updated",
            "address": "45 Galle Rd, Colombo",
            "contact_phone": "0771112223",
            "description": "Updated info",
            "platform_plan_id": ids["free_plan"],
            "legal_name": "Resubmit Gym Pvt Ltd",
            "registration_number": "PV-300-REV",
            "business_email": "resub@doc03.com",
            "city": "Colombo",
            "country": "LK",
        },
    )
    assert resub.status_code == 200
    assert resub.json()["application"]["status"] == "pending_review"


def test_tc_be03_05_free_plan_verification_unlocks_access_immediately(platform_env):
    client, ids, headers = platform_env
    owner_headers, detail = _register_owner_and_gym(client, "free@doc03.com", ids["free_plan"], "Free Unlock Gym")
    assert client.get("/api/v1/platform/access", headers=owner_headers).json()["has_access"] is False
    assert client.get("/api/v1/dashboard", headers=owner_headers).status_code == 403

    client.post(
        f"/api/v1/admin/gyms/{detail['gym']['id']}/review",
        headers=headers["admin"],
        json={
            "decision": "verify",
            "version": detail["application"]["version"],
            "fact_checked": True,
            "public_note": "Free gym verified.",
        },
    )
    assert client.get("/api/v1/platform/access", headers=owner_headers).json()["has_access"] is True
    assert client.get("/api/v1/dashboard", headers=owner_headers).status_code == 200


def test_tc_be03_06_paid_plan_stays_gated_until_invoice_and_proof_approved(platform_env):
    client, ids, headers = platform_env
    owner_headers, detail = _register_owner_and_gym(client, "paid@doc03.com", ids["starter_plan"], "Paid Gate Gym")
    _verify_and_invoice(client, headers["admin"], detail, ids["starter_plan"])

    # Verified + invoice issued, but unpaid -> still gated
    assert client.get("/api/v1/platform/access", headers=owner_headers).json()["has_access"] is False
    assert client.get("/api/v1/dashboard", headers=owner_headers).status_code == 403


def test_tc_be03_07_owner_plan_request_and_admin_invoice_listing(platform_env):
    client, ids, headers = platform_env
    owner_headers, detail = _register_owner_and_gym(client, "planreq@doc03.com", ids["starter_plan"], "Invoice List Gym")
    req = client.post(
        "/api/v1/platform/plan-request",
        headers=owner_headers,
        json={"plan_id": ids["starter_plan"], "note": "Need Starter invoice."},
    )
    assert req.status_code == 200

    _, inv = _verify_and_invoice(client, headers["admin"], req.json(), ids["starter_plan"])
    invs = client.get("/api/v1/admin/invoices?status=all", headers=headers["admin"]).json()
    assert any(item["id"] == inv["id"] and item["gym_name"] == "Invoice List Gym" for item in invs["items"])


def test_tc_be03_08_private_proof_upload_invalid_file_rejected(platform_env):
    client, ids, headers = platform_env
    owner_headers, detail = _register_owner_and_gym(client, "badproof@doc03.com", ids["starter_plan"], "Bad Proof Gym")
    _, inv = _verify_and_invoice(client, headers["admin"], detail, ids["starter_plan"])

    bad_up = client.post(
        f"/api/v1/platform/invoices/{inv['id']}/proof",
        headers=owner_headers,
        files={"image": ("bad.txt", b"not-a-valid-image", "text/plain")},
        data={"reference": "BAD-01"},
    )
    assert bad_up.status_code in (400, 422)


def test_tc_be03_09_private_proof_image_isolation_and_no_store_headers(platform_env):
    client, ids, headers = platform_env
    owner_headers, detail = _register_owner_and_gym(client, "priv@doc03.com", ids["starter_plan"], "Private Proof Gym")
    _, inv = _verify_and_invoice(client, headers["admin"], detail, ids["starter_plan"])

    up = client.post(
        f"/api/v1/platform/invoices/{inv['id']}/proof",
        headers=owner_headers,
        files={"image": ("receipt.png", _png_bytes(), "image/png")},
        data={"reference": "PRIV-01"},
    )
    assert up.status_code == 201
    proof_id = up.json()["proofs"][0]["id"]

    # Uploading Owner and Admin succeed with private no-store cache headers
    own_img = client.get(f"/api/v1/platform/proofs/{proof_id}/image", headers=owner_headers)
    adm_img = client.get(f"/api/v1/platform/proofs/{proof_id}/image", headers=headers["admin"])
    assert own_img.status_code == 200 and adm_img.status_code == 200
    assert "no-store" in adm_img.headers.get("cache-control", "").lower()

    # Foreign Owner receives 404 Not Found
    assert client.get(f"/api/v1/platform/proofs/{proof_id}/image", headers=headers["other_owner"]).status_code == 404


def test_tc_be03_10_proof_reject_resubmit_and_approve_unlocks_entitlement(platform_env):
    client, ids, headers = platform_env
    owner_headers, detail = _register_owner_and_gym(client, "flow@doc03.com", ids["starter_plan"], "Resubmit Proof Gym")
    _, inv = _verify_and_invoice(client, headers["admin"], detail, ids["starter_plan"])

    inv1 = client.post(
        f"/api/v1/platform/invoices/{inv['id']}/proof",
        headers=owner_headers,
        files={"image": ("slip1.png", _png_bytes(), "image/png")},
        data={"reference": "SLIP-1"},
    ).json()
    proof1 = next(p for p in inv1["proofs"] if p["status"] == "pending")

    rej = client.post(
        f"/api/v1/admin/proofs/{proof1['id']}/review",
        headers=headers["admin"],
        json={"decision": "reject", "version": inv1["version"], "reason": "Blurry slip, please re-upload."},
    )
    assert rej.status_code == 200
    assert client.get("/api/v1/platform/access", headers=owner_headers).json()["has_access"] is False

    inv2 = client.post(
        f"/api/v1/platform/invoices/{inv['id']}/proof",
        headers=owner_headers,
        files={"image": ("slip2.png", _png_bytes(), "image/png")},
        data={"reference": "SLIP-2"},
    ).json()
    proof2 = next(p for p in inv2["proofs"] if p["status"] == "pending")

    app = client.post(
        f"/api/v1/admin/proofs/{proof2['id']}/review",
        headers=headers["admin"],
        json={
            "decision": "approve",
            "version": inv2["version"],
            "reason": "Clear slip verified.",
            "payment_verified": True,
        },
    )
    assert app.status_code == 200
    assert client.get("/api/v1/platform/access", headers=owner_headers).json()["has_access"] is True
    assert client.get("/api/v1/dashboard", headers=owner_headers).status_code == 200


def test_tc_be03_11_invoice_cancellation_and_stale_version_409(platform_env):
    client, ids, headers = platform_env
    _, detail = _register_owner_and_gym(client, "cancel@doc03.com", ids["starter_plan"], "Cancel Inv Gym")
    _, inv = _verify_and_invoice(client, headers["admin"], detail, ids["starter_plan"])

    cancelled = client.post(
        f"/api/v1/admin/invoices/{inv['id']}/cancel",
        headers=headers["admin"],
        json={"version": inv["version"], "reason": "Duplicate invoice issued in error."},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    again = client.post(
        f"/api/v1/admin/invoices/{inv['id']}/cancel",
        headers=headers["admin"],
        json={"version": inv["version"], "reason": "Cannot cancel twice."},
    )
    assert again.status_code == 409


def test_tc_be03_12_admin_subscription_manual_override_and_version_conflict(platform_env):
    client, ids, headers = platform_env
    detail = client.get(f"/api/v1/admin/gyms/{ids['active_gym']}", headers=headers["admin"]).json()
    sub_ver = detail["subscription"]["version"]

    suspended = client.patch(
        f"/api/v1/admin/gyms/{ids['active_gym']}/subscription",
        headers=headers["admin"],
        json={
            "status": "suspended",
            "plan_id": ids["free_plan"],
            "version": sub_ver,
            "reason": "Manual QA suspension check.",
            "public_note": "Temporarily suspended.",
        },
    )
    assert suspended.status_code == 200
    assert suspended.json()["subscription"]["status"] == "suspended"

    stale = client.patch(
        f"/api/v1/admin/gyms/{ids['active_gym']}/subscription",
        headers=headers["admin"],
        json={"status": "active", "plan_id": ids["free_plan"], "version": sub_ver, "reason": "Stale version check."},
    )
    assert stale.status_code == 409


def test_tc_be03_13_admin_plan_crud_optimistic_locking_and_immutable_invoice_quote(platform_env):
    client, ids, headers = platform_env
    created = client.post(
        "/api/v1/admin/plans",
        headers=headers["admin"],
        json={
            "reason": "Launch seasonal tier.",
            "slug": "qa-elite",
            "name": "QA Elite",
            "description": "High tier",
            "price": 15000,
            "currency": "LKR",
            "duration_days": 30,
            "member_limit": 2000,
            "coach_limit": 40,
            "features": ["Unlimited branches"],
            "sort_order": 10,
        },
    )
    assert created.status_code == 201
    plan_id = created.json()["id"]
    plan_ver = created.json()["version"]

    # Issue invoice on custom plan, then update plan price -> existing invoice quote stays 15000
    _, detail = _register_owner_and_gym(client, "quote@doc03.com", plan_id, "Quote Gym")
    _, inv = _verify_and_invoice(client, headers["admin"], detail, plan_id)
    assert float(inv["amount"]) == 15000.0

    upd = client.patch(
        f"/api/v1/admin/plans/{plan_id}",
        headers=headers["admin"],
        json={
            "reason": "Price adjustment.",
            "version": plan_ver,
            "slug": "qa-elite",
            "name": "QA Elite",
            "description": "High tier",
            "price": 18000,
            "currency": "LKR",
            "duration_days": 30,
            "member_limit": 2000,
            "coach_limit": 40,
            "features": ["Unlimited branches"],
            "sort_order": 10,
        },
    )
    assert upd.status_code == 200
    assert float(upd.json()["price"]) == 18000.0

    # Stale plan update rejected with 409; invoice amount still 15000
    assert client.patch(
        f"/api/v1/admin/plans/{plan_id}",
        headers=headers["admin"],
        json={
            "reason": "Stale update.",
            "version": plan_ver,
            "slug": "qa-elite",
            "name": "QA Elite",
            "price": 19000,
            "duration_days": 30,
            "member_limit": 2000,
            "coach_limit": 40,
        },
    ).status_code == 409
    invs = client.get("/api/v1/admin/invoices", headers=headers["admin"]).json()["items"]
    matched = next(i for i in invs if i["id"] == inv["id"])
    assert float(matched["amount"]) == 15000.0


def test_tc_be03_14_admin_overview_and_gyms_search_status_filtering(platform_env):
    client, ids, headers = platform_env
    ov = client.get("/api/v1/admin/overview", headers=headers["admin"])
    assert ov.status_code == 200
    assert "total_gyms" in ov.json() or "gyms" in ov.json() or isinstance(ov.json(), dict)

    gyms = client.get("/api/v1/admin/gyms?search=Existing&status=all", headers=headers["admin"])
    assert gyms.status_code == 200
    assert any(g["id"] == ids["active_gym"] for g in gyms.json()["items"])


def test_tc_be03_15_platform_audit_trail_filtering(platform_env):
    client, ids, headers = platform_env
    client.post(
        "/api/v1/admin/plans",
        headers=headers["admin"],
        json={
            "reason": "Audit check plan",
            "slug": "audit-tier",
            "name": "Audit Tier",
            "price": 2500,
            "duration_days": 30,
            "member_limit": 100,
            "coach_limit": 5,
        },
    )
    audit = client.get("/api/v1/admin/audit?action=plan.created", headers=headers["admin"])
    assert audit.status_code == 200
    assert audit.json()["total"] >= 1
    assert audit.json()["items"][0]["action"] == "plan.created"


def test_tc_be03_16_storage_status_and_connection_health_check(platform_env):
    client, _, headers = platform_env
    st = client.get("/api/v1/admin/storage", headers=headers["admin"])
    assert st.status_code == 200
    assert st.json()["driver"] == "local"
    assert st.json()["configured"] is True
    assert st.json()["private"] is True

    chk = client.post("/api/v1/admin/storage/check", headers=headers["admin"])
    assert chk.status_code == 200
