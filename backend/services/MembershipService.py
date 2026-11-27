"""Create and maintain the gym's membership options."""

from fastapi import HTTPException
from backend.models import MembershipPlan
from backend.repositories import MembershipRepository as repository
from backend.repositories.common import row_dict, save_changes


def list_plans(db, actor):
    query = repository.plans_query(db, actor.gym_id)
    if actor.role != "owner":
        query = query.filter(MembershipPlan.is_active.is_(True))
    return [row_dict(item) for item in query.order_by(MembershipPlan.price).all()]


def create_plan(db, actor, form):
    item = MembershipPlan(gym_id=actor.gym_id, **form.model_dump())
    db.add(item)
    save_changes(db)
    return row_dict(item)


def update_plan(db, actor, plan_id, form):
    item = repository.find_in_gym(db, actor.gym_id, plan_id)
    if item is None:
        raise HTTPException(404, "Plan not found.")
    for key, value in form.model_dump().items():
        setattr(item, key, value)
    save_changes(db)
    return row_dict(item)
