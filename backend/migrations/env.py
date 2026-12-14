"""Alembic environment configured for SpotterX PostgreSQL and test SQLite."""

from logging.config import fileConfig
import os

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import make_url

# Importing backend.database loads .env; importing models registers all tables on Base.metadata.
from backend.database import Base
from backend.models import *  # noqa: F401, F403
from backend.models.ExercisePackModel import ExercisePack  # noqa: F401
from backend.models.NotificationModel import SupportTicket  # noqa: F401
from backend.models.WorkoutPlanModel import Exercise  # noqa: F401
from backend.models.WorkoutTrackingModel import CompletedSet  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _migration_url() -> str:
    """Prefer DIRECT_URL for direct DDL access; fall back to DATABASE_URL."""
    raw = (os.getenv("DIRECT_URL") or os.getenv("DATABASE_URL") or "").strip()
    if not raw:
        raise RuntimeError(
            "Set DIRECT_URL or DATABASE_URL before running Alembic migrations."
        )
    url = make_url(raw)
    if url.drivername == "sqlite" and os.getenv("ALLOW_SQLITE") == "1":
        return str(url)
    if url.drivername in {"postgres", "postgresql", "postgresql+psycopg"}:
        url = url.set(drivername="postgresql+psycopg")
        if "sslmode" not in url.query:
            url = url.update_query_dict({"sslmode": "require"})
        return url.render_as_string(hide_password=False)
    raise RuntimeError("Unsupported database URL for Alembic migrations.")


def run_migrations_offline() -> None:
    context.configure(
        url=_migration_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = create_engine(_migration_url(), poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
