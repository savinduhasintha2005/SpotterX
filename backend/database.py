"""Shared SQLAlchemy configuration for Supabase PostgreSQL."""

import os
from collections.abc import Generator
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import DeclarativeBase, Session

# Resolve from this file so starting the API from another directory still works.
environment_file = os.getenv("SPOTTERX_ENV_FILE")
if environment_file is None:
    environment_file = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(environment_file, interpolate=False)


class DatabaseConfigurationError(RuntimeError):
    """The application PostgreSQL connection settings are missing or invalid."""


class Base(DeclarativeBase):
    """Base class for the application's database models."""


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Create the shared engine on first use, without connecting at import time."""
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise DatabaseConfigurationError(
            "Set DATABASE_URL in the project root .env or process environment."
        )

    try:
        url = make_url(database_url)
        # SQLite is an explicit option for isolated automated tests.
        if url.drivername == "sqlite" and os.getenv("ALLOW_SQLITE") == "1":
            from sqlalchemy import event

            engine = create_engine(url, connect_args={"check_same_thread": False})

            @event.listens_for(engine, "connect")
            def enable_foreign_keys(connection, connection_record):
                connection.execute("PRAGMA foreign_keys=ON")

            return engine
        if url.drivername not in {"postgres", "postgresql", "postgresql+psycopg"}:
            raise ValueError("A PostgreSQL URL is required.")
        if not url.host or not url.username or not url.database:
            raise ValueError("A host, username, and database name are required.")
    except (ArgumentError, ValueError):
        # Do not include the original URL or password in configuration errors.
        raise DatabaseConfigurationError(
            "DATABASE_URL must be a valid PostgreSQL connection URI."
        ) from None

    url = url.set(drivername="postgresql+psycopg")
    if "sslmode" not in url.query:
        url = url.update_query_dict({"sslmode": "require"})

    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=0,
        pool_timeout=10,
        hide_parameters=True,
        connect_args={
            "connect_timeout": 10,
            # Compatible with Supabase's transaction pooler as well as session mode.
            "prepare_threshold": None,
        },
    )


def get_db() -> Generator[Session, None, None]:
    """Yield one request-scoped session; callers explicitly commit writes."""
    # Requests own a short-lived session. Keep the records we just committed
    # usable without re-fetching every account/profile over a remote DB link.
    with Session(get_engine(), autoflush=False, expire_on_commit=False) as session:
        yield session
