"""Tests for S3-M1 platform review, invoices, private proofs and entitlements."""

import io
import os
import tempfile
import unittest
from datetime import timedelta

os.environ.setdefault("SPOTTERX_ENV_FILE", "")
os.environ["APP_ENV"] = "testing"

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from backend.bootstrap import ensure_plans
from backend.database import Base, get_db
from backend.main import app
from backend.models import User
from backend.security import create_token, hash_password
from backend.time import now


def _receipt_bytes():
    out = io.BytesIO()
    Image.new("RGB", (400, 300), "white").save(out, format="PNG")
    return out.getvalue()


class PlatformApprovalApiTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        os.environ["STORAGE_DRIVER"] = "local"
        os.environ["LOCAL_STORAGE_PATH"] = os.path.join(self.tmpdir.name, "receipts")
        db_path = os.path.join(self.tmpdir.name, "platform_test.sqlite")
        self.engine = create_engine(
            f"sqlite:///{db_path}",
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(self.engine, "connect")
        def _fk(conn, _record):
            conn.execute("PRAGMA foreign_keys=ON")

        Base.metadata.create_all(self.engine)
        with Session(self.engine) as db:
            ensure_plans(db)
            admin = User(
                name="Platform Admin",
                email="admin@example.com",
                role="platform_admin",
                gym_id=None,
                password_hash=hash_password("StudyPassword1234"),
            )
            db.add(admin)
            db.commit()
            self.admin_headers = {"Authorization": "Bearer " + create_token(admin)}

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

    def _register_gym(self, plan_slug="starter", email="owner1@example.com"):
        reg = self.client.post(
            "/api/v1/auth/register-owner",
            json={"name": "Owner One", "email": email, "password": "StudyPassword1234"},
        )
        self.assertEqual(reg.status_code, 201, reg.text)
        owner_headers = {"Authorization": "Bearer " + reg.json()["access_token"]}
        plans = self.client.get("/api/v1/platform/plans").json()
        plan = next(p for p in plans if p["slug"] == plan_slug)
        created = self.client.post(
            "/api/v1/gyms",
            headers=owner_headers,
            json={
                "name": "Apex Gym",
                "address": "42 Galle Rd, Colombo",
                "contact_phone": "0771234567",
                "description": "Strength and conditioning",
                "platform_plan_id": plan["id"],
                "legal_name": "Apex Fitness Pvt Ltd",
                "registration_number": "PV-1001",
                "business_email": email,
                "city": "Colombo",
                "country": "LK",
                "website": "https://example.com",
                "owner_statement": "Verified gym business.",
            },
        )
        self.assertEqual(created.status_code, 201, created.text)
        return owner_headers, created.json()

    def _verify_gym(self, detail):
        return self.client.post(
            f"/api/v1/admin/gyms/{detail['gym']['id']}/review",
            headers=self.admin_headers,
            json={
                "decision": "verify",
                "version": detail["application"]["version"],
                "fact_checked": True,
                "public_note": "Verified business registration and phone.",
                "internal_note": "Internal check OK.",
            },
        )

    def _issue_invoice(self, detail):
        plan_id = detail["application"]["requested_plan"]["id"]
        resp = self.client.post(
            f"/api/v1/admin/gyms/{detail['gym']['id']}/invoices",
            headers=self.admin_headers,
            json={
                "plan_id": plan_id,
                "payment_url": "https://example.com/pay/inv-1",
                "instructions": "Include invoice number.",
                "due_at": (now() + timedelta(days=5)).isoformat(),
                "reason": "Initial subscription invoice.",
            },
        )
        self.assertEqual(resp.status_code, 201, resp.text)
        return resp.json()

    def test_pending_branch_gated_and_free_plan_unlocks_on_verify(self):
        owner_headers, detail = self._register_gym(plan_slug="free", email="free@example.com")
        self.assertFalse(detail["subscription"]["has_access"])
        for path in ("/api/v1/dashboard", "/api/v1/members", "/api/v1/coaches"):
            res = self.client.get(path, headers=owner_headers)
            self.assertEqual(res.status_code, 403)
            self.assertEqual(res.json()["detail"]["code"], "subscription_required")

        # Must confirm fact_checked=True
        bad_verify = self.client.post(
            f"/api/v1/admin/gyms/{detail['gym']['id']}/review",
            headers=self.admin_headers,
            json={
                "decision": "verify",
                "version": detail["application"]["version"],
                "fact_checked": False,
                "public_note": "Skipped verification.",
            },
        )
        self.assertEqual(bad_verify.status_code, 422)

        verified = self._verify_gym(detail)
        self.assertEqual(verified.status_code, 200, verified.text)
        self.assertTrue(verified.json()["subscription"]["has_access"])
        self.assertEqual(self.client.get("/api/v1/dashboard", headers=owner_headers).status_code, 200)
        me = self.client.get("/api/v1/platform/me", headers=owner_headers).json()
        self.assertNotIn("internal_note", me["application"])

    def test_paid_invoice_proof_resubmit_entitlement_and_immutable_quote(self):
        owner1, detail1 = self._register_gym(plan_slug="starter", email="paid1@example.com")
        owner2, _ = self._register_gym(plan_slug="starter", email="paid2@example.com")
        self.assertEqual(self._verify_gym(detail1).status_code, 200)

        # Verified but unpaid -> still gated
        self.assertFalse(
            self.client.get("/api/v1/platform/access", headers=owner1).json()["has_access"]
        )
        self.assertEqual(self.client.get("/api/v1/dashboard", headers=owner1).status_code, 403)

        invoice = self._issue_invoice(detail1)
        quoted_amount = invoice["amount"]
        quoted_member_limit = invoice["member_limit"]

        # Change starter plan price/limits after invoice issuance -> quote must remain immutable
        plans = self.client.get("/api/v1/admin/plans", headers=self.admin_headers).json()
        starter = next(p for p in plans if p["id"] == invoice["plan_id"])
        patch_plan = self.client.patch(
            f"/api/v1/admin/plans/{starter['id']}",
            headers=self.admin_headers,
            json={
                "slug": starter["slug"],
                "name": starter["name"],
                "description": starter["description"],
                "price": "9900.00",
                "currency": starter["currency"],
                "duration_days": starter["duration_days"],
                "member_limit": 12,
                "coach_limit": 1,
                "features": starter["features"],
                "is_active": starter["is_active"],
                "sort_order": starter["sort_order"],
                "version": starter["version"],
                "reason": "Update plan pricing for future quotes only.",
            },
        )
        self.assertEqual(patch_plan.status_code, 200, patch_plan.text)

        # Foreign owner cannot upload proof for another gym's invoice
        foreign_upload = self.client.post(
            f"/api/v1/platform/invoices/{invoice['id']}/proof",
            headers=owner2,
            files={"image": ("receipt.png", _receipt_bytes(), "image/png")},
            data={"reference": "FOREIGN-1"},
        )
        self.assertEqual(foreign_upload.status_code, 404)

        # Owner 1 uploads first proof -> reject -> resubmit
        up1 = self.client.post(
            f"/api/v1/platform/invoices/{invoice['id']}/proof",
            headers=owner1,
            files={"image": ("receipt.png", _receipt_bytes(), "image/png")},
            data={"reference": "BANK-1"},
        )
        self.assertEqual(up1.status_code, 201, up1.text)
        inv1 = up1.json()
        proof1 = inv1["proofs"][0]
        self.assertNotIn("object_key", proof1)

        # Foreign owner cannot view private proof image
        self.assertEqual(self.client.get(proof1["image_url"], headers=owner2).status_code, 404)
        self.assertEqual(self.client.get(proof1["image_url"], headers=owner1).status_code, 200)
        self.assertEqual(
            self.client.get(proof1["image_url"], headers=self.admin_headers).status_code, 200
        )

        # Reject first proof
        rej = self.client.post(
            f"/api/v1/admin/proofs/{proof1['id']}/review",
            headers=self.admin_headers,
            json={
                "decision": "reject",
                "version": inv1["version"],
                "reason": "Blurry reference number.",
                "payment_verified": False,
            },
        )
        self.assertEqual(rej.status_code, 200, rej.text)
        self.assertFalse(rej.json()["subscription"]["has_access"])

        # Repeated decision on stale version returns 409
        stale = self.client.post(
            f"/api/v1/admin/proofs/{proof1['id']}/review",
            headers=self.admin_headers,
            json={
                "decision": "reject",
                "version": inv1["version"],
                "reason": "Duplicate decision attempt.",
                "payment_verified": False,
            },
        )
        self.assertEqual(stale.status_code, 409)

        # Resubmit clearer proof and approve
        up2 = self.client.post(
            f"/api/v1/platform/invoices/{invoice['id']}/proof",
            headers=owner1,
            files={"image": ("receipt.png", _receipt_bytes(), "image/png")},
            data={"reference": "BANK-2"},
        )
        self.assertEqual(up2.status_code, 201, up2.text)
        inv2 = up2.json()
        proof2 = inv2["proofs"][0]
        self.assertEqual(len(inv2["proofs"]), 2)

        approved = self.client.post(
            f"/api/v1/admin/proofs/{proof2['id']}/review",
            headers=self.admin_headers,
            json={
                "decision": "approve",
                "version": inv2["version"],
                "reason": "Confirmed bank settlement.",
                "payment_verified": True,
            },
        )
        self.assertEqual(approved.status_code, 200, approved.text)
        body = approved.json()
        self.assertTrue(body["subscription"]["has_access"])
        self.assertEqual(body["subscription"]["member_limit"], quoted_member_limit)
        self.assertEqual(body["invoices"][0]["amount"], quoted_amount)

        # Access refreshed
        self.assertTrue(
            self.client.get("/api/v1/platform/access", headers=owner1).json()["has_access"]
        )
        self.assertEqual(self.client.get("/api/v1/dashboard", headers=owner1).status_code, 200)

    def test_storage_failure_rejects_cleanly_without_persisting_proof(self):
        owner1, detail1 = self._register_gym(plan_slug="starter", email="storagefail@example.com")
        self.assertEqual(self._verify_gym(detail1).status_code, 200)
        invoice = self._issue_invoice(detail1)

        prev_driver = os.environ.get("STORAGE_DRIVER")
        os.environ["STORAGE_DRIVER"] = "cloudinary"
        saved_keys = {
            k: os.environ.pop(k, None)
            for k in ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET")
        }
        try:
            resp = self.client.post(
                f"/api/v1/platform/invoices/{invoice['id']}/proof",
                headers=owner1,
                files={"image": ("receipt.png", _receipt_bytes(), "image/png")},
                data={"reference": "FAIL-STORAGE"},
            )
            self.assertEqual(resp.status_code, 503)
            me = self.client.get("/api/v1/platform/me", headers=owner1).json()
            self.assertFalse(me["storage_ready"])
            self.assertEqual(me["invoices"][0]["status"], "awaiting_payment")
            self.assertEqual(me["invoices"][0]["proofs"], [])
        finally:
            if prev_driver is not None:
                os.environ["STORAGE_DRIVER"] = prev_driver
            for k, v in saved_keys.items():
                if v is not None:
                    os.environ[k] = v

    def test_invalid_proof_cancel_resubmit_and_role_boundaries(self):
        owner1, detail1 = self._register_gym(plan_slug="starter", email="cancel@example.com")
        # Request changes -> owner resubmits application -> still gated until verified & paid
        req_changes = self.client.post(
            f"/api/v1/admin/gyms/{detail1['gym']['id']}/review",
            headers=self.admin_headers,
            json={
                "decision": "request_changes",
                "version": detail1["application"]["version"],
                "fact_checked": False,
                "public_note": "Please clarify business registration number.",
            },
        )
        self.assertEqual(req_changes.status_code, 200)
        resub = self.client.patch(
            "/api/v1/platform/application",
            headers=owner1,
            json={
                "name": "Apex Gym",
                "address": "42 Galle Rd, Colombo",
                "contact_phone": "0771234567",
                "description": "Strength and conditioning",
                "platform_plan_id": detail1["application"]["requested_plan"]["id"],
                "legal_name": "Apex Fitness Pvt Ltd",
                "registration_number": "PV-1001-REV",
                "business_email": "cancel@example.com",
                "city": "Colombo",
                "country": "LK",
                "website": "https://example.com",
                "owner_statement": "Updated registration number.",
            },
        )
        self.assertEqual(resub.status_code, 200, resub.text)
        self.assertFalse(resub.json()["subscription"]["has_access"])

        verified = self._verify_gym(resub.json())
        self.assertEqual(verified.status_code, 200)
        invoice = self._issue_invoice(verified.json())

        # Invalid image & oversized image reject cleanly
        self.assertEqual(
            self.client.post(
                f"/api/v1/platform/invoices/{invoice['id']}/proof",
                headers=owner1,
                files={"image": ("bad.svg", b"<svg>bad</svg>", "image/svg+xml")},
                data={"reference": "BAD-1"},
            ).status_code,
            422,
        )
        self.assertEqual(
            self.client.post(
                f"/api/v1/platform/invoices/{invoice['id']}/proof",
                headers=owner1,
                files={"image": ("big.png", b"a" * (5 * 1024 * 1024 + 1), "image/png")},
                data={"reference": "BIG-1"},
            ).status_code,
            413,
        )

        # Valid upload then unverified approval rejected (422)
        up = self.client.post(
            f"/api/v1/platform/invoices/{invoice['id']}/proof",
            headers=owner1,
            files={"image": ("receipt.png", _receipt_bytes(), "image/png")},
            data={"reference": "BANK-OK"},
        ).json()
        proof = up["proofs"][0]
        self.assertEqual(
            self.client.post(
                f"/api/v1/admin/proofs/{proof['id']}/review",
                headers=self.admin_headers,
                json={
                    "decision": "approve",
                    "version": up["version"],
                    "reason": "Checked screenshot only.",
                    "payment_verified": False,
                },
            ).status_code,
            422,
        )

        # Cancel invoice preserves evidence, marks proof rejected, and blocks new uploads
        cancelled = self.client.post(
            f"/api/v1/admin/invoices/{invoice['id']}/cancel",
            headers=self.admin_headers,
            json={"version": up["version"], "reason": "Issued for wrong billing cycle."},
        )
        self.assertEqual(cancelled.status_code, 200, cancelled.text)
        self.assertEqual(cancelled.json()["status"], "cancelled")
        self.assertEqual(cancelled.json()["proofs"][0]["status"], "rejected")
        self.assertEqual(self.client.get(proof["image_url"], headers=owner1).status_code, 200)
        self.assertEqual(
            self.client.post(
                f"/api/v1/platform/invoices/{invoice['id']}/proof",
                headers=owner1,
                files={"image": ("receipt.png", _receipt_bytes(), "image/png")},
                data={"reference": "LATE-1"},
            ).status_code,
            409,
        )

        # Role boundaries: owner cannot call admin routes; admin cannot call gym routes
        self.assertEqual(self.client.get("/api/v1/admin/gyms", headers=owner1).status_code, 403)
        self.assertEqual(
            self.client.get("/api/v1/members", headers=self.admin_headers).status_code, 403
        )

    def test_same_owner_branch_isolation_only_unlocks_paid_branch(self):
        owner, branch1 = self._register_gym(plan_slug="starter", email="multi@example.com")
        branch2_resp = self.client.post(
            "/api/v1/gyms/branches",
            headers=owner,
            json={
                "name": "Apex Kandy",
                "address": "10 Peradeniya Rd, Kandy",
                "contact_phone": "0779876543",
                "description": "Second branch",
                "platform_plan_id": branch1["application"]["requested_plan"]["id"],
                "legal_name": "Apex Kandy Pvt Ltd",
                "registration_number": "PV-2002",
                "business_email": "multi@example.com",
                "city": "Kandy",
                "country": "LK",
                "website": "https://example.com",
                "owner_statement": "Second branch application.",
            },
        )
        self.assertEqual(branch2_resp.status_code, 201, branch2_resp.text)
        branch2 = branch2_resp.json()

        # Verify & approve payment ONLY for branch 1
        self.assertEqual(self._verify_gym(branch1).status_code, 200)
        inv1 = self._issue_invoice(branch1)
        up1 = self.client.post(
            f"/api/v1/platform/invoices/{inv1['id']}/proof",
            headers=owner,
            files={"image": ("receipt.png", _receipt_bytes(), "image/png")},
            data={"reference": "BR1-PAY"},
        ).json()
        approved = self.client.post(
            f"/api/v1/admin/proofs/{up1['proofs'][0]['id']}/review",
            headers=self.admin_headers,
            json={
                "decision": "approve",
                "version": up1["version"],
                "reason": "Branch 1 bank settlement confirmed.",
                "payment_verified": True,
            },
        )
        self.assertEqual(approved.status_code, 200)
        self.assertTrue(self.client.get("/api/v1/platform/access", headers=owner).json()["has_access"])

        # Switch owner to unpaid branch 2 -> branch 2 remains gated and cannot read branch 1 proof
        sel2 = self.client.post(
            f"/api/v1/gyms/branches/{branch2['gym']['id']}/select", headers=owner
        )
        self.assertEqual(sel2.status_code, 200, sel2.text)
        self.assertFalse(
            self.client.get("/api/v1/platform/access", headers=owner).json()["has_access"]
        )
        self.assertEqual(self.client.get("/api/v1/dashboard", headers=owner).status_code, 403)
        self.assertEqual(
            self.client.get(up1["proofs"][0]["image_url"], headers=owner).status_code, 404
        )


if __name__ == "__main__":
    unittest.main()