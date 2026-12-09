from typing import Literal
from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import owner, staff
from backend.models import ExercisePack, User
from backend.schemas.WorkoutPlanSchema import ExercisePackForm
from backend.services import ExercisePackService as service

router = APIRouter(prefix="/exercise-packs", tags=["Exercise packs"])


@router.get("")
def directory(
    search: str = Query("", max_length=100),
    category: str = Query("", max_length=30),
    source: Literal["all", "gym", "starter"] = "all",
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: User = Depends(staff),
    db: Session = Depends(get_db),
):
    query = db.query(ExercisePack).filter(ExercisePack.gym_id == user.gym_id)
    if category:
        query = query.filter(ExercisePack.category == category)
    if search:
        query = query.filter(
            or_(
                ExercisePack.title.ilike("%" + search + "%"),
                ExercisePack.category.ilike("%" + search + "%"),
            )
        )
    gym_count = query.count() if source != "starter" else 0
    starters = [
        pack
        for pack in service.starter_data()
        if source != "gym"
        and (not category or pack["category"] == category)
        and (
            not search
            or search.casefold() in (pack["title"] + " " + pack["category"]).casefold()
        )
    ]
    rows = []
    if offset < gym_count:
        rows = [
            service.pack_data(pack)
            for pack in query.order_by(
                ExercisePack.updated_at.desc(), ExercisePack.id.desc()
            )
            .offset(offset)
            .limit(limit)
        ]
    start = max(0, offset - gym_count)
    rows.extend(starters[start : start + limit - len(rows)])
    return {"items": rows, "total": gym_count + len(starters)}


@router.post("", status_code=201)
def create(
    form: ExercisePackForm,
    user: User = Depends(owner),
    db: Session = Depends(get_db),
):
    return service.save_pack(db, user, form)


@router.get("/{pack_id}")
def read(pack_id: str, user: User = Depends(staff), db: Session = Depends(get_db)):
    return service.read_pack(db, user, pack_id)


@router.patch("/{pack_id}")
def update(
    pack_id: int,
    form: ExercisePackForm,
    user: User = Depends(owner),
    db: Session = Depends(get_db),
):
    return service.save_pack(db, user, form, pack_id=pack_id)
