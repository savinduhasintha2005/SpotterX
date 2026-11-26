from pydantic import EmailStr, Field
from Backend.schemas.common import FormSchema, PasswordForm


class CoachDetails(FormSchema):
    name: str = Field(min_length=2, max_length=100)
    phone: str = Field(default="", max_length=25)
    specialty: str = Field(min_length=2, max_length=100)
    bio: str = Field(default="", max_length=1000)


class CoachCreate(CoachDetails, PasswordForm):
    email: EmailStr


class CoachUpdate(CoachDetails):
    is_active: bool = True
