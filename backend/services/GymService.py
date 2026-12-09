# Backend/services/GymService.py (Member 8 Branch Logic)
from fastapi import HTTPException
from sqlalchemy import func
from backend.models import Gym, GymApplication, GymSubscription, PlatformPlan, User
from backend.repositories.common import row_dict, save_changes
from backend.services.PlatformService import (
    account_data,
    audit,
    effective_status,
    has_access,
    submit_application,
)


def require_owner(actor):
    """Enforce that only users with the 'owner' role can manage gym branches."""
    if actor.role != "owner":
        raise HTTPException(403, "Only an owner can manage branches.")


def list_branches(db, actor):
    """Fetch all branch applications belonging to the owner and compute active member/coach totals."""
    require_owner(actor)
    rows = (
        db.query(Gym, GymApplication, GymSubscription, PlatformPlan)
        .join(GymApplication, GymApplication.gym_id == Gym.id)
        .join(GymSubscription, GymSubscription.gym_id == Gym.id)
        .join(PlatformPlan, PlatformPlan.id == GymSubscription.plan_id)
        .filter(GymApplication.owner_id == actor.id)
        .order_by(Gym.id)
        .all()
    )
    gym_ids = [gym.id for gym, _, _, _ in rows]
    counts = {
        (gym_id, role): count
        for gym_id, role, count in db.query(User.gym_id, User.role, func.count(User.id))
        .filter(
            User.gym_id.in_(gym_ids),
            User.role.in_(("member", "coach")),
            User.is_active.is_(True),
        )
        .group_by(User.gym_id, User.role)
        .all()
    }
    items = []
    for gym, application, subscription, plan in rows:
        data = row_dict(gym)
        data.update(
            city=application.city,
            application_status=application.status,
            subscription_status=effective_status(subscription),
            can_access_gym=has_access(subscription),
            platform_plan_name=plan.name,
            member_count=counts.get((gym.id, "member"), 0),
            coach_count=counts.get((gym.id, "coach"), 0),
            is_current=gym.id == actor.gym_id,
        )
        items.append(data)
    return {"items": items, "total": len(items)}


def switch_branch(db, actor, gym_id):
    """Atomic branch selection with row locking and audit logging."""
    require_owner(actor)
    account = db.query(User).filter(User.id == actor.id).with_for_update().one()
    application = (
        db.query(GymApplication)
        .filter(GymApplication.gym_id == gym_id, GymApplication.owner_id == account.id)
        .first()
    )
    if application is None:
        raise HTTPException(404, "Branch not found.")
    account.gym_id = gym_id
    audit(db, account.id, "branch.selected", "Owner selected a branch.", gym_id)
    save_changes(db)
    return account_data(db, account)
