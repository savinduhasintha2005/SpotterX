# Backend/routers/UserRouter.py
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import User
from backend.schemas.UserSchema import ProfileForm
from backend.services.UserService import update_profile

router = APIRouter(prefix="/users", tags=["Account"])


@router.patch("/me")
def update(
    form: ProfileForm,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update current user's profile details (name, phone, avatar) without changing role or email."""
    return update_profile(db, user, form)
