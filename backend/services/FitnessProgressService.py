"""Validate progress entries and keep the profile at its latest measurement."""

from fastapi import HTTPException
from backend.models import FitnessProgress, MemberProfile
from backend.repositories.common import row_dict, save_changes
from backend.time import today
from backend.repositories.FitnessProgressRepository import find_on_date


def progress_data(entry):
    result = row_dict(entry)
    result["bmi"] = round(entry.weight_kg / ((entry.height_cm / 100) ** 2), 1)
    return result


def record_progress(db, actor, form, entry_id=None):
    if form.recorded_on > today() or form.recorded_on < actor.joined_on:
        raise HTTPException(422, "Choose a date between your joining date and today.")
    # Profile edits and measurement writes serialize on the same member row.
    profile = (
        db.query(MemberProfile)
        .filter(MemberProfile.user_id == actor.id)
        .with_for_update()
        .populate_existing()
        .one()
    )
    entry = None
    if entry_id is not None:
        entry = (
            db.query(FitnessProgress)
            .filter(
                FitnessProgress.id == entry_id, FitnessProgress.member_id == actor.id
            )
            .first()
        )
        if entry is None:
            raise HTTPException(404, "Measurement not found.")
    existing = find_on_date(db, actor.id, form.recorded_on)
    if existing and existing.id != entry_id:
        raise HTTPException(409, "A measurement already exists for this date.")
    if entry is None:
        entry = FitnessProgress(member_id=actor.id, **form.model_dump())
        db.add(entry)
    else:
        for key, value in form.model_dump().items():
            setattr(entry, key, value)
    db.flush()
    newest = (
        db.query(FitnessProgress)
        .filter(FitnessProgress.member_id == actor.id)
        .order_by(FitnessProgress.recorded_on.desc())
        .first()
    )
    profile.weight_kg = newest.weight_kg
    profile.height_cm = newest.height_cm
    save_changes(db)
    return progress_data(entry)
