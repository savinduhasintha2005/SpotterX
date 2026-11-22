# Backend/services/PlatformService.py (account_data Serializer)
from Backend.models import GymSubscription, PlatformPlan
from Backend.repositories.common import row_dict


def account_data(db, user):
    """Sanitize user record and augment with gym access, limits, and subscription status."""
    result = row_dict(user)
    result["is_platform_admin"] = user.role == "platform_admin"
    result["can_access_gym"] = False
    result["subscription_status"] = None
    if user.gym_id:
        row = (
            db.query(GymSubscription, PlatformPlan.name)
            .join(PlatformPlan, PlatformPlan.id == GymSubscription.plan_id)
            .filter(GymSubscription.gym_id == user.gym_id)
            .first()
        )
        sub = row[0] if row else None
        result["can_access_gym"] = has_access(sub)
        result["subscription_status"] = effective_status(sub)
        if sub:
            result["member_limit"] = sub.member_limit
            result["coach_limit"] = sub.coach_limit
            result["platform_plan_name"] = row[1]
    return result
