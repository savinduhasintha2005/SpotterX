from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


PaymentMethod = Literal["Cash", "Card", "Bank Transfer", "Online"]


class PaymentCreate(BaseModel):
    member_id: int = Field(..., gt=0)
    amount: Optional[Decimal] = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    paid_on: Optional[date] = None
    period_start: date
    period_end: date
    method: PaymentMethod = "Cash"
    reference: str = Field(default="", max_length=100)

    @model_validator(mode="after")
    def validate_period_dates(self) -> "PaymentCreate":
        if self.period_end < self.period_start:
            raise ValueError("period_end must be on or after period_start.")
        return self


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    gym_id: int
    member_id: int
    member_name: str
    member_avatar_seed: str
    receipt_number: str
    recorded_by: int
    amount: Decimal
    paid_on: date
    period_start: date
    period_end: date
    method: str
    reference: str
    renewal_date: Optional[date] = None


class PaymentListResponse(BaseModel):
    items: list[PaymentResponse]
    total: int


class PaymentSummaryResponse(BaseModel):
    gym_id: Optional[int] = None
    total_count: int
    total_amount: Decimal
    current_month_count: int
    current_month_amount: Decimal