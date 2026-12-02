"""Record daily check-ins and read attendance within the caller's scope."""

from sqlalchemy.exc import IntegrityError

from backend.models import Attendance, MemberProfile, User
from backend.repositories.UserRepository import active_gym_accounts
from backend.time import today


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

def find_visit(db, member_id, visit_date):
    return (
        db.query(Attendance)
        .filter(Attendance.member_id == member_id, Attendance.visit_date == visit_date)
        .first()
    )


def check_in_today(db, actor):
    member_id = actor.id
    gym_id = actor.gym_id
    # Lock the member row so concurrent requests serialize even on the first visit.
    account = (
        active_gym_accounts(db, gym_id, "member")
        .filter(User.id == member_id, User.token_version == actor.token_version)
        .with_for_update()
        .first()
    )
    if account is None:
        return None

    visit_date = today()
    visit = find_visit(db, member_id, visit_date)
    if visit is not None:
        return visit

    visit = Attendance(member_id=member_id, gym_id=gym_id, visit_date=visit_date)
    db.add(visit)
    try:
        db.flush()
        db.refresh(visit)
        db.commit()
    except IntegrityError:
        # The unique constraint also protects writers on databases without row locks.
        db.rollback()
        visit = find_visit(db, member_id, visit_date)
        if visit is None:
            raise
    return visit
