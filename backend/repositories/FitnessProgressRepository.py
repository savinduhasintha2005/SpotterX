"""Progress measurements are ordered by their measurement date."""

from backend.models import FitnessProgress


def history_query(db, member_id):
    return db.query(FitnessProgress).filter(FitnessProgress.member_id == member_id)


def chronological_entries(db, member_id):
    return history_query(db, member_id).order_by(FitnessProgress.recorded_on).all()


def find_on_date(db, member_id, recorded_on):
    return (
        history_query(db, member_id)
        .filter(FitnessProgress.recorded_on == recorded_on)
        .first()
    )
