"""Maintain dated measurements and the member's latest profile metrics."""

from fastapi import HTTPException

from backend.dependencies import accessible_member
from backend.models import FitnessProgress, MemberProfile
from backend.repositories.common import row_dict, save_changes
from backend.repositories.FitnessProgressRepository import find_on_date
from backend.time import today


def calculate_bmi(weight_kg, height_cm):
    return round(weight_kg / ((height_cm / 100) ** 2), 1)


def progress_data(entry):
    return {**row_dict(entry), "bmi": calculate_bmi(entry.weight_kg, entry.height_cm)}


def lock_measurements(db, actor, member_id):
    if actor.role not in ("owner", "member"):
        raise HTTPException(403, "Only the member or the gym owner can change measurements.")
    account, _ = accessible_member(db, actor, member_id)
    # Serialize all changes with the owner profile editor.
    profile = (
        db.query(MemberProfile)
        .filter(MemberProfile.user_id == account.id)
        .with_for_update()
        .populate_existing()
        .one()
    )
    return account, profile


def find_entry(db, member_id, entry_id):
    entry = db.get(FitnessProgress, entry_id)
    if entry is None or entry.member_id != member_id:
        raise HTTPException(404, "Measurement not found.")
    return entry


def sync_latest_measurement(db, profile):
    db.flush()
    newest = (
        db.query(FitnessProgress)
        .filter(FitnessProgress.member_id == profile.user_id)
        .order_by(FitnessProgress.recorded_on.desc(), FitnessProgress.id.desc())
        .first()
    )
    if newest is not None:
        profile.weight_kg = newest.weight_kg
        profile.height_cm = newest.height_cm


def record_progress(db, actor, form, member_id=None, entry_id=None):
    account, profile = lock_measurements(db, actor, member_id if member_id is not None else actor.id)
    entry = find_entry(db, account.id, entry_id) if entry_id is not None else None
    date_unchanged = entry is not None and entry.recorded_on == form.recorded_on
    if not date_unchanged and not account.joined_on <= form.recorded_on <= today():
        raise HTTPException(422, "Choose a date between the member's joining date and today.")
    existing = find_on_date(db, account.id, form.recorded_on)
    if existing is not None and existing.id != entry_id:
        raise HTTPException(409, "A measurement already exists for this date.")
    if entry is None:
        entry = FitnessProgress(member_id=account.id, **form.model_dump())
        db.add(entry)
    else:
        for key, value in form.model_dump().items():
            setattr(entry, key, value)
    sync_latest_measurement(db, profile)
    save_changes(db)
    return progress_data(entry)


def delete_progress(db, actor, member_id, entry_id):
    _, profile = lock_measurements(db, actor, member_id)
    db.delete(find_entry(db, member_id, entry_id))
    sync_latest_measurement(db, profile)
    save_changes(db)
    return {"deleted": True, "id": entry_id}
