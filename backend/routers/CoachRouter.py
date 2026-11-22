from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from Backend.database import get_db
from Backend.dependencies import owner, coach
from Backend.models import User
from Backend.schemas.CoachSchema import CoachCreate, CoachUpdate
from Backend.services import CoachService as service
from Backend.services.MemberService import list_members
from Backend.repositories.CoachRepository import directory_query

router = APIRouter(prefix="/coaches", tags=["Coaches"])


@router.get("/me/members")
def roster(
    limit: int = Query(100, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(coach),
    db: Session = Depends(get_db),
):
    return list_members(db, user, "", limit, offset)


@router.get("")
def directory(
    limit: int = Query(100, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(owner),
    db: Session = Depends(get_db),
):
    query = directory_query(db, user.gym_id)
    return {
        "items": service.coach_data_many(
            db, query.order_by(User.name).offset(offset).limit(limit).all()
        ),
        "total": query.count(),
    }


@router.post("", status_code=201)
def create(
    form: CoachCreate, user: User = Depends(owner), db: Session = Depends(get_db)
):
    return service.create_coach(db, user, form)


@router.get("/{coach_id}")
def read(coach_id: int, user: User = Depends(owner), db: Session = Depends(get_db)):
    return service.coach_data(db, service.get_coach(db, user, coach_id))


@router.patch("/{coach_id}")
def update(
    coach_id: int,
    form: CoachUpdate,
    user: User = Depends(owner),
    db: Session = Depends(get_db),
):
    return service.update_coach(db, user, coach_id, form)
