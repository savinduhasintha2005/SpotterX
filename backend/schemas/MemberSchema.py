from datetime import date
from pydantic import EmailStr, Field
from Backend.schemas.common import FormSchema, PasswordForm


class MemberDetails(FormSchema):
    name: str = Field(min_length=2, max_length=100)
    phone: str = Field(default="", max_length=25)
    age: int = Field(ge=16, le=100)
    height_cm: float = Field(ge=80, le=250)
    weight_kg: float = Field(ge=20, le=400)
    target_weight_kg: float = Field(ge=20, le=400)
    fitness_goal: str = Field(min_length=2, max_length=80)
    coach_id: int = Field(gt=0)
    membership_plan_id: int = Field(gt=0)
    renewal_date: date


class MemberCreate(MemberDetails, PasswordForm):
    email: EmailStr


class MemberUpdate(MemberDetails):
    is_active: bool = True
