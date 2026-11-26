"""Shared validation rules for API forms."""

import re
from pydantic import BaseModel, ConfigDict, Field, field_validator


class FormSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class PasswordForm(FormSchema):
    password: str = Field(min_length=12, max_length=72)

    @field_validator("password")
    @classmethod
    def check_password(cls, value):
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 bytes.")
        if not re.search(r"[A-Za-z]", value) or not re.search(r"[0-9]", value):
            raise ValueError("Password needs at least one letter and one number.")
        return value
