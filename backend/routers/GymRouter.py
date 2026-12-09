# Backend/routers/GymRouter.py (Member 8 Branch Endpoints)
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.dependencies import get_current_user, owner, gym_context
from backend.models import User
from backend.schemas.GymSchema import GymForm
from backend.schemas.PlatformSchema import GymApplicationForm
from backend.services.PlatformService import submit_application
from backend.repositories.GymRepository import find_by_id
from backend.repositories.common import row_dict, save_changes
from backend.services import GymService as service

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


@router.post("", status_code=201)
def create(
    form: GymApplicationForm,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role != "owner":
        raise HTTPException(403, "Only an owner can create a gym.")
    return submit_application(db, user, form)


@router.get("/me")
def read(user: User = Depends(gym_context), db: Session = Depends(get_db)):
    return row_dict(find_by_id(db, user.gym_id))


@router.patch("/me")
def update(form: GymForm, user: User = Depends(owner), db: Session = Depends(get_db)):
    gym = find_by_id(db, user.gym_id)
    for key, value in form.model_dump().items():
        setattr(gym, key, value)
    save_changes(db)
    return row_dict(gym)
