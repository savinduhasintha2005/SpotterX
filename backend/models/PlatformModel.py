"""Platform subscriptions are separate from each gym's member billing."""

from uuid import uuid4
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from Backend.database import Base
from Backend.time import now


class PlatformPlan(Base):
    __tablename__ = "platform_plans"
    __table_args__ = (
        CheckConstraint("price >= 0", name="ck_platform_plan_price"),
        CheckConstraint("member_limit > 0", name="ck_platform_member_limit"),
        CheckConstraint("coach_limit > 0", name="ck_platform_coach_limit"),
    )
    id = Column(Integer, primary_key=True)
    slug = Column(String(40), unique=True, nullable=False)
    name = Column(String(80), nullable=False)
    description = Column(String(500), nullable=False, default="")
    price = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), nullable=False, default="LKR")
    duration_days = Column(Integer, nullable=False, default=30)
    member_limit = Column(Integer, nullable=False, default=100)
    coach_limit = Column(Integer, nullable=False, default=2)
    features = Column(JSON, nullable=False, default=list)
    is_active = Column(Boolean, nullable=False, default=True)
    sort_order = Column(Integer, nullable=False, default=0)
    version = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), nullable=False, default=now)


class GymApplication(Base):
    __tablename__ = "gym_applications"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending_review','changes_requested','verified','rejected')",
            name="ck_gym_application_status",
        ),
    )
    id = Column(Integer, primary_key=True)
    gym_id = Column(Integer, ForeignKey("gyms.id"), unique=True, nullable=False)
    owner_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    requested_plan_id = Column(Integer, ForeignKey("platform_plans.id"), nullable=False)
    legal_name = Column(String(160), nullable=False)
    registration_number = Column(String(80), nullable=False, default="")
    business_email = Column(String(254), nullable=False)
    city = Column(String(100), nullable=False)
    country = Column(String(2), nullable=False, default="LK")
    website = Column(String(500), nullable=False, default="")
    owner_statement = Column(Text, nullable=False, default="")
    status = Column(String(30), nullable=False, default="pending_review", index=True)
    public_note = Column(Text, nullable=False, default="")
    internal_note = Column(Text, nullable=False, default="")
    verified_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    submitted_at = Column(DateTime(timezone=True), nullable=False, default=now)
    updated_at = Column(
        DateTime(timezone=True), nullable=False, default=now, onupdate=now
    )
    version = Column(Integer, nullable=False, default=1)


class GymSubscription(Base):
    __tablename__ = "gym_subscriptions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','active','past_due','suspended','cancelled')",
            name="ck_gym_subscription_status",
        ),
    )
    id = Column(Integer, primary_key=True)
    gym_id = Column(Integer, ForeignKey("gyms.id"), unique=True, nullable=False)
    plan_id = Column(Integer, ForeignKey("platform_plans.id"), nullable=False)
    billing_price = Column(Numeric(12, 2), nullable=False, default=0)
    billing_currency = Column(String(3), nullable=False, default="LKR")
    billing_duration_days = Column(Integer, nullable=False, default=30)
    status = Column(String(20), nullable=False, default="pending", index=True)
    current_period_start = Column(DateTime(timezone=True), nullable=True)
    current_period_end = Column(DateTime(timezone=True), nullable=True)
    member_limit = Column(Integer, nullable=False, default=100)
    coach_limit = Column(Integer, nullable=False, default=2)
    public_note = Column(Text, nullable=False, default="")
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_at = Column(
        DateTime(timezone=True), nullable=False, default=now, onupdate=now
    )
    version = Column(Integer, nullable=False, default=1)


class PlatformInvoice(Base):
    __tablename__ = "platform_invoices"
    __table_args__ = (
        CheckConstraint(
            "status IN ('awaiting_payment','proof_submitted','approved','rejected','cancelled')",
            name="ck_platform_invoice_status",
        ),
        CheckConstraint("amount > 0", name="ck_platform_invoice_amount"),
    )
    id = Column(Integer, primary_key=True)
    invoice_number = Column(
        String(40),
        unique=True,
        nullable=False,
        default=lambda: "SXP-" + uuid4().hex[:12].upper(),
    )
    gym_id = Column(Integer, ForeignKey("gyms.id"), nullable=False, index=True)
    plan_id = Column(Integer, ForeignKey("platform_plans.id"), nullable=False)
    plan_name = Column(String(80), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), nullable=False, default="LKR")
    duration_days = Column(Integer, nullable=False)
    member_limit = Column(Integer, nullable=False)
    coach_limit = Column(Integer, nullable=False)
    payment_url = Column(String(2000), nullable=False)
    instructions = Column(Text, nullable=False, default="")
    status = Column(String(30), nullable=False, default="awaiting_payment", index=True)
    due_at = Column(DateTime(timezone=True), nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=now)
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    decision_note = Column(Text, nullable=False, default="")
    version = Column(Integer, nullable=False, default=1)


class PaymentProof(Base):
    __tablename__ = "platform_payment_proofs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','approved','rejected')",
            name="ck_payment_proof_status",
        ),
    )
    id = Column(Integer, primary_key=True)
    invoice_id = Column(
        Integer, ForeignKey("platform_invoices.id"), nullable=False, index=True
    )
    gym_id = Column(Integer, ForeignKey("gyms.id"), nullable=False, index=True)
    uploaded_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    object_key = Column(String(500), unique=True, nullable=False)
    storage_driver = Column(String(20), nullable=False)
    content_type = Column(String(40), nullable=False, default="image/jpeg")
    size_bytes = Column(Integer, nullable=False)
    sha256 = Column(String(64), nullable=False)
    reference = Column(String(120), nullable=False, default="")
    status = Column(String(20), nullable=False, default="pending")
    uploaded_at = Column(DateTime(timezone=True), nullable=False, default=now)
    reviewed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    review_note = Column(Text, nullable=False, default="")


class PlatformAudit(Base):
    __tablename__ = "platform_audit"
    id = Column(Integer, primary_key=True)
    gym_id = Column(Integer, ForeignKey("gyms.id"), nullable=True, index=True)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    action = Column(String(80), nullable=False, index=True)
    reason = Column(Text, nullable=False)
    details = Column(JSON, nullable=False, default=dict)
    created_at = Column(
        DateTime(timezone=True), nullable=False, default=now, index=True
    )


class LoginSession(Base):
    __tablename__ = "login_sessions"
    id = Column(String(40), primary_key=True, default=lambda: uuid4().hex)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    token_hash = Column(String(64), nullable=False)
    csrf_hash = Column(String(64), nullable=False)
    token_version = Column(Integer, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    last_seen_at = Column(DateTime(timezone=True), nullable=False, default=now)
    created_at = Column(DateTime(timezone=True), nullable=False, default=now)
    revoked_at = Column(DateTime(timezone=True), nullable=True)


class LoginThrottle(Base):
    __tablename__ = "login_throttle"
    key = Column(String(64), primary_key=True)
    window_start = Column(DateTime(timezone=True), nullable=False, default=now)
    attempts = Column(Integer, nullable=False, default=0)
