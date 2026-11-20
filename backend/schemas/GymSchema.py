from pydantic import Field

try:
    from Backend.schemas.common import FormSchema
except ImportError:
    from backend.schemas.common import FormSchema


class GymForm(FormSchema):
    """Schema for gym branch metadata validation."""

    name: str = Field(min_length=2, max_length=100)
    address: str = Field(min_length=2, max_length=250)
    contact_phone: str = Field(default="", max_length=25)
    description: str = Field(default="", max_length=1000)
