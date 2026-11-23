from Backend.services.SessionService import aware
from Backend.time import now


def effective_status(subscription):
    if subscription is None:
        return "pending"
    if (
        subscription.status == "active"
        and subscription.current_period_end
        and aware(subscription.current_period_end) <= now()
    ):
        return "past_due"
    return subscription.status


def has_access(subscription):
    return effective_status(subscription) == "active"