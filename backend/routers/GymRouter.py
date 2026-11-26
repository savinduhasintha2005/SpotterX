# Backend/routers/GymRouter.py (Member 8 Branch Endpoints)
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from Backend.database import get_db
from Backend.dependencies import get_current_user, owner, gym_context
from Backend.models import User
from Backend.schemas.PlatformSchema import GymApplicationForm
from Backend.services.PlatformService import submit_application
from Backend.services import GymService as service

router = APIRouter(prefix="/gyms", tags=["Gym"])


@router.get("/branches")
def branches(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """List all branches belonging to the authenticated owner with aggregate member/coach counts."""
    return service.list_branches(db, user)


@router.post("/branches", status_code=201)
def create_branch(
    form: GymApplicationForm,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new gym branch application without disrupting the owner's active branch."""
    service.require_owner(user)
    return submit_application(db, user, form, new_branch=True)


@router.post("/branches/{gym_id}/select")
def select_branch(
    gym_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Switch the owner's active workspace branch with atomic row-level locking."""
    return service.switch_branch(db, user, gym_id)
