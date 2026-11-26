from decimal import Decimal
from pydantic import Field
from backend.schemas.common import FormSchema


class MembershipForm(FormSchema):
    name: str = Field(min_length=2, max_length=80)
    price: Decimal = Field(gt=0, le=10000000, decimal_places=2)
    duration_days: int = Field(default=30, ge=1, le=366)
    description: str = Field(
        default="Full gym access and coach support", max_length=500
    )
    is_active: bool = True
