"""Baseline SpotterX schema (Sprint 1 & Sprint 2 tables and constraints).

Revision ID: 0001_baseline_schema
Revises:
Create Date: 2026-12-07
"""

from alembic import op

from backend.database import Base
from backend.models import *  # noqa: F401, F403
from backend.models.ExercisePackModel import ExercisePack  # noqa: F401
from backend.models.NotificationModel import SupportTicket  # noqa: F401
from backend.models.WorkoutPlanModel import Exercise  # noqa: F401
from backend.models.WorkoutTrackingModel import CompletedSet  # noqa: F401

revision = "0001_baseline_schema"
down_revision = None
branch_labels = None
depends_on = None

_SPRINT3_TABLES = {"exercise_packs"}


def upgrade() -> None:
    bind = op.get_bind()
    for table in Base.metadata.sorted_tables:
        if table.name not in _SPRINT3_TABLES:
            table.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for table in reversed(Base.metadata.sorted_tables):
        if table.name not in _SPRINT3_TABLES:
            table.drop(bind=bind, checkfirst=True)
