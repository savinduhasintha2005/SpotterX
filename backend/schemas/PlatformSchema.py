"""Platform application, subscription and payment-review form validation."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from urllib.parse import urlsplit
from pydantic import EmailStr, Field, field_validator
from backend.schemas.common import FormSchema
from backend.schemas.GymSchema import GymForm


def https_url(value):
    parsed = urlsplit(value)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        raise ValueError("Enter a complete HTTPS URL without embedded credentials.")
    return value


class GymApplicationForm(GymForm):
    platform_plan_id: int = Field(gt=0)
    legal_name: str = Field(min_length=2, max_length=160)
    registration_number: str = Field(default="", max_length=80)
    business_email: EmailStr
    city: str = Field(min_length=2, max_length=100)
    country: str = Field(default="LK", pattern="^[A-Z]{2}$")
    website: str = Field(default="", max_length=500)
    owner_statement: str = Field(default="", max_length=2000)

    @field_validator("website")
    @classmethod
    def check_website(cls, value):
        return https_url(value) if value else ""


class PlatformPlanForm(FormSchema):
    reason: str = Field(min_length=5, max_length=2000)
    version: int = Field(default=1, ge=1)
    slug: str = Field(pattern="^[a-z][a-z0-9-]{1,39}$")
    name: str = Field(min_length=2, max_length=80)
    description: str = Field(default="", max_length=500)
    price: Decimal = Field(ge=0, le=10000000, decimal_places=2)
    currency: Literal["LKR"] = "LKR"
    duration_days: int = Field(ge=1, le=366)
    member_limit: int = Field(ge=1, le=100000)
    coach_limit: int = Field(ge=1, le=1000)
    features: list[str] = Field(default_factory=list, max_length=20)
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0, le=100)

    @field_validator("features")
    @classmethod
    def check_features(cls, values):
        if any(not item.strip() or len(item) > 160 for item in values):
            raise ValueError("Plan benefits must contain 1–160 characters each.")
        return [item.strip() for item in values]


class ApplicationDecision(FormSchema):
    decision: Literal["verify", "request_changes", "reject"]
    version: int = Field(ge=1)
    fact_checked: bool = False
    public_note: str = Field(min_length=5, max_length=2000)
    internal_note: str = Field(default="", max_length=3000)


class InvoiceForm(FormSchema):
    plan_id: int = Field(gt=0)
    payment_url: str = Field(max_length=2000)
    instructions: str = Field(default="", max_length=2000)
    due_at: datetime
    reason: str = Field(min_length=5, max_length=2000)

    @field_validator("payment_url")
    @classmethod
    def check_url(cls, value):
        return https_url(value)


class ProofDecision(FormSchema):
    decision: Literal["approve", "reject"]
    version: int = Field(ge=1)
    reason: str = Field(min_length=5, max_length=2000)
    payment_verified: bool = False


class SubscriptionChange(FormSchema):
    status: Literal["pending", "active", "past_due", "suspended", "cancelled"]
    plan_id: int = Field(gt=0)
    period_end: datetime | None = None
    version: int = Field(ge=1)
    reason: str = Field(min_length=5, max_length=2000)
    public_note: str = Field(default="", max_length=2000)


class PlanRequest(FormSchema):
    plan_id: int = Field(gt=0)
    note: str = Field(default="", max_length=1000)


class ReasonForm(FormSchema):
    version: int = Field(ge=1)
    reason: str = Field(min_length=5, max_length=2000)
