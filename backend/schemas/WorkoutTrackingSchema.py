from pydantic import Field
from backend.schemas.common import FormSchema


class SetForm(FormSchema):
    exercise_id: int = Field(gt=0)
    set_number: int = Field(ge=1, le=10)
    actual_reps: int = Field(ge=1, le=200)
    weight_kg: float = Field(default=0, ge=0, le=600)
