"""Add Sprint 3 exercise_packs table and exercises.demo_key column.

Revision ID: 0002_sprint3_exercise_packs
Revises: 0001_baseline_schema
Create Date: 2026-12-07
"""

from alembic import op
import sqlalchemy as sa

from backend.database import Base
from backend.models.ExercisePackModel import ExercisePack  # noqa: F401

revision = "0002_sprint3_exercise_packs"
down_revision = "0001_baseline_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if inspector.has_table("exercises"):
        columns = {col["name"] for col in inspector.get_columns("exercises")}
        if "demo_key" not in columns:
            op.add_column(
                "exercises",
                sa.Column(
                    "demo_key",
                    sa.String(length=40),
                    nullable=False,
                    server_default="",
                ),
            )

    Base.metadata.tables["exercise_packs"].create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.tables["exercise_packs"].drop(bind=bind, checkfirst=True)
