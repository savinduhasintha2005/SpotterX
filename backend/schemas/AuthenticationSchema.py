from typing import Literal
from pydantic import EmailStr, Field
from backend.schemas.common import FormSchema, PasswordForm


class OwnerRegister(PasswordForm):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr


class LoginForm(FormSchema):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)
    role: Literal["owner", "coach", "member"] | None = None


class PasswordChange(PasswordForm):
    current_password: str = Field(min_length=1, max_length=200)
