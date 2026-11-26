"""Platform application, subscription and payment-review form validation."""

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


class ApplicationDecision(FormSchema):
    decision: Literal["verify", "request_changes", "reject"]
    version: int = Field(ge=1)
    fact_checked: bool = False
    public_note: str = Field(min_length=5, max_length=2000)
    internal_note: str = Field(default="", max_length=3000)
