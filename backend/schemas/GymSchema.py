# Backend/schemas/GymSchema.py
from pydantic import Field
from Backend.schemas.common import FormSchema


class GymForm(FormSchema):
    name: str = Field(min_length=2, max_length=100)
    address: str = Field(min_length=2, max_length=250)
    contact_phone: str = Field(default="", max_length=25)
    description: str = Field(default="", max_length=1000)
