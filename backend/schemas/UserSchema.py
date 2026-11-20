from typing import Literal
from pydantic import Field

try:
    from Backend.schemas.common import FormSchema
except ImportError:
    from backend.schemas.common import FormSchema


class ProfileForm(FormSchema):
    """Schema for account profile update validation."""

    name: str = Field(min_length=2, max_length=100)
    phone: str = Field(default="", max_length=25)
    avatar_style: Literal["notionists", "lorelei", "adventurer", "bottts"] | None = None
