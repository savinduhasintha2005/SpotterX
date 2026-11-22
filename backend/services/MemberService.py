from Backend.models import MemberProfile, MembershipPlan, User
from Backend.repositories.common import row_dict
from Backend.time import today


def member_data_many(db, accounts):
    if not accounts:
        return []

    member_ids = [account.id for account in accounts]
    current_day = today()
    rows = (
        db.query(MemberProfile, User.name, MembershipPlan.name, MembershipPlan.price)
        .select_from(MemberProfile)
        .join(User, User.id == MemberProfile.coach_id)
        .join(MembershipPlan, MembershipPlan.id == MemberProfile.membership_plan_id)
        .filter(MemberProfile.user_id.in_(member_ids))
        .all()
    )

    profiles = {row[0].user_id: row for row in rows}
    results = []

    for account in accounts:
        profile, coach_name, plan_name, plan_price = profiles[account.id]
        result = row_dict(account)
        result.update(row_dict(profile))
        result.update(
            {
                "coach_name": coach_name,
                "plan_name": plan_name,
                "plan_price": float(plan_price),
                "bmi": round(profile.weight_kg / ((profile.height_cm / 100) ** 2), 1),
                "membership_status": (
                    "active" if profile.renewal_date >= current_day else "expired"
                ),
            }
        )
        results.append(result)

    return results


def member_data(db, account):
    return member_data_many(db, [account])[0]