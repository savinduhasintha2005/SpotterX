"""Membership plan queries are scoped to one gym."""

from backend.models import MembershipPlan


def plans_query(db, gym_id):
    return db.query(MembershipPlan).filter(MembershipPlan.gym_id == gym_id)


def find_in_gym(db, gym_id, plan_id):
    return plans_query(db, gym_id).filter(MembershipPlan.id == plan_id).first()
