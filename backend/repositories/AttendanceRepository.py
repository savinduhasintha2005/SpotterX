"""Read check-ins using gym, role and assigned-member filters."""

from backend.models import Attendance, MemberProfile, User


def history_query(db, actor):
    query = db.query(Attendance).filter(Attendance.gym_id == actor.gym_id)
    if actor.role == "member":
        query = query.filter(Attendance.member_id == actor.id)
    elif actor.role == "coach":
        query = (
            query.join(MemberProfile, MemberProfile.user_id == Attendance.member_id)
            .join(User, User.id == MemberProfile.user_id)
            .filter(MemberProfile.coach_id == actor.id, User.is_active.is_(True))
        )
    return query

# Task 01 
def find_visit(db, member_id, visit_date):
    return (
        db.query(Attendance)
        .filter(Attendance.member_id == member_id, Attendance.visit_date == visit_date)
        .first()
    )
