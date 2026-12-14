from datetime import date
from pydantic import Field
from backend.schemas.common import FormSchema


class ProgressForm(FormSchema):
    recorded_on: date
    weight_kg: float = Field(ge=20, le=400)
    height_cm: float = Field(ge=80, le=250)
    notes: str = Field(default="", max_length=500)
