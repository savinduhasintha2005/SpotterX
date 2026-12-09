
"""Create and maintain the gym's membership options."""

from fastapi import HTTPException

from backend.models import MembershipPlan
from backend.repositories import MembershipRepository as repository
from backend.repositories.common import row_dict, save_changes


def list_plans(db, actor):
    """Return membership plans belonging to the actor's gym."""

    query = repository.plans_query(
        db,
        actor.gym_id,
    )

    if actor.role != "owner":
        query = query.filter(
            MembershipPlan.is_active.is_(True)
        )

    rows = query.order_by(
        MembershipPlan.price
    ).all()

    return [
        row_dict(item)
        for item in rows
    ]


def create_plan(db, actor, form):
    """Create a membership plan for the current gym."""

    item = MembershipPlan(
        gym_id=actor.gym_id,
        **form.model_dump(),
    )

    db.add(item)

    save_changes(db)

    return row_dict(item)


def update_plan(db, actor, plan_id, form):
    """Update an existing membership plan."""

    item = repository.find_in_gym(
        db,
        actor.gym_id,
        plan_id,
    )

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Plan not found.",
        )

    updates = form.model_dump(
        exclude_unset=True,
        exclude_none=True,
    )

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No valid fields provided for update.",
        )

    for key, value in updates.items():
        setattr(item, key, value)

    save_changes(db)

    return row_dict(item)
