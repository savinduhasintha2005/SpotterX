
from decimal import Decimal

from pydantic import Field

from backend.schemas.common import FormSchema


class MembershipForm(FormSchema):
    """Schema for creating a membership plan."""

    name: str = Field(
        min_length=2,
        max_length=80,
    )

    price: Decimal = Field(
        gt=0,
        le=10000000,
        decimal_places=2,
    )

    duration_days: int = Field(
        default=30,
        ge=1,
        le=366,
    )

    description: str = Field(
        default="Full gym access and coach support",
        max_length=500,
    )

    is_active: bool = True


class MembershipUpdateForm(FormSchema):
    """Schema for partially updating a membership plan."""

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=80,
    )

    price: Decimal | None = Field(
        default=None,
        gt=0,
        le=10000000,
        decimal_places=2,
    )

    duration_days: int | None = Field(
        default=None,
        ge=1,
        le=366,
    )

    description: str | None = Field(
        default=None,
        max_length=500,
    )

    is_active: bool | None = None
