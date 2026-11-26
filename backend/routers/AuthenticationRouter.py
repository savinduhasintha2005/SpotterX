# Backend/routers/AuthenticationRouter.py (Profile Read Endpoint)
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from Backend.database import get_db
from Backend.dependencies import get_current_user
from Backend.models import User
from Backend.services.PlatformService import account_data

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Return the authenticated user's profile, role, active branch, and permissions."""
    return account_data(db, user)
