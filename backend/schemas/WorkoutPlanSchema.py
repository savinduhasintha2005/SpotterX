from datetime import date
from pydantic import Field

from backend.schemas.common import FormSchema


class ExerciseForm(FormSchema):
    name: str = Field(min_length=2, max_length=100)
    demo_key: str = Field(default="", max_length=40, pattern=r"^[a-z0-9-]*$")
    sets: int = Field(ge=1, le=10)
    reps: str = Field(min_length=1, max_length=30)
    rest_seconds: int = Field(default=60, ge=0, le=600)
    instructions: str = Field(default="", max_length=1000)


class ExercisePackForm(FormSchema):
    title: str = Field(min_length=2, max_length=100)
    category: str = Field(default="Full body", min_length=2, max_length=30)
    duration_minutes: int = Field(default=50, ge=5, le=240)
    notes: str = Field(default="", max_length=2000)
    exercises: list[ExerciseForm] = Field(min_length=1, max_length=30)

class WorkoutForm(ExercisePackForm):
    member_id: int = Field(gt=0)
    scheduled_date: date

class CopyWorkoutForm(FormSchema):
    member_id: int = Field(gt=0)
    scheduled_date: date
    draft: ExercisePackForm | None = None
