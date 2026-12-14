"""Tests for S3-DB versioned Alembic migrations, data preservation, and startup."""

import os
import tempfile
import unittest
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from backend.bootstrap import ensure_plans
from backend.database import get_engine
from backend.main import app


class MigrationAndStartupTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(prefix="spotterx-s3db-")
        self.prev_env = {
            k: os.environ.get(k)
            for k in ("DATABASE_URL", "DIRECT_URL", "ALLOW_SQLITE", "SPOTTERX_ENV_FILE")
        }
        get_engine.cache_clear()

    def tearDown(self):
        try:
            get_engine().dispose()
        except Exception:
            pass
        get_engine.cache_clear()
        for key, value in self.prev_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self.temp_dir.cleanup()

    def _alembic_cfg(self, db_path: Path) -> Config:
        url = f"sqlite:///{db_path}"
        os.environ["SPOTTERX_ENV_FILE"] = os.devnull
        os.environ["ALLOW_SQLITE"] = "1"
        os.environ["DATABASE_URL"] = url
        os.environ["DIRECT_URL"] = url
        get_engine.cache_clear()
        return Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"))

    def test_clean_install_migrations_constraints_and_health(self):
        db_path = Path(self.temp_dir.name) / "clean.sqlite3"
        cfg = self._alembic_cfg(db_path)

        command.upgrade(cfg, "head")
        # Re-running upgrade head must be repeatable/idempotent.
        command.upgrade(cfg, "head")

        engine = create_engine(
            f"sqlite:///{db_path}", connect_args={"check_same_thread": False}
        )
        try:
            tables = set(inspect(engine).get_table_names())
            for expected in (
                "alembic_version",
                "gyms",
                "users",
                "payments",
                "attendance",
                "workout_plans",
                "exercises",
                "workout_sessions",
                "completed_sets",
                "exercise_packs",
            ):
                self.assertIn(expected, tables)

            with engine.begin() as conn:
                conn.execute(text("PRAGMA foreign_keys=ON"))
                version = conn.execute(
                    text("SELECT version_num FROM alembic_version")
                ).scalar_one()
                self.assertEqual(version, "0002_sprint3_exercise_packs")

                # Role CheckConstraint must reject unknown roles.
                with self.assertRaises(IntegrityError):
                    conn.execute(
                        text(
                            "INSERT INTO users (avatar_style, avatar_seed, name, email, "
                            "password_hash, role, phone, is_active, token_version, joined_on) "
                            "VALUES ('notionists', 'seed', 'Bad', 'bad@example.com', 'x', "
                            "'superuser', '', 1, 0, '2026-12-07')"
                        )
                    )
        finally:
            engine.dispose()

        # Bootstrap plans & verify FastAPI health endpoints.
        app_engine = get_engine()
        from sqlalchemy.orm import Session

        with Session(app_engine) as db:
            ensure_plans(db)
            db.commit()

        client = TestClient(app)
        self.assertEqual(client.get("/health").json(), {"status": "ok"})
        self.assertEqual(
            client.get("/health/db").json(), {"status": "ok", "database": "connected"}
        )

    def test_existing_data_upgrade_preserves_records(self):
        db_path = Path(self.temp_dir.name) / "existing.sqlite3"
        cfg = self._alembic_cfg(db_path)

        # Simulate a representative pre-Sprint-3 schema (baseline without exercise_packs or demo_key).
        command.upgrade(cfg, "0001_baseline_schema")

        engine = create_engine(
            f"sqlite:///{db_path}", connect_args={"check_same_thread": False}
        )
        try:
            with engine.begin() as conn:
                # Drop demo_key to simulate an older Sprint 1/2 exercises table.
                conn.execute(text("ALTER TABLE exercises DROP COLUMN demo_key"))
                conn.execute(
                    text(
                        "INSERT INTO gyms (id, name, address, contact_phone, description, currency, member_limit) "
                        "VALUES (1, 'Legacy Gym', 'Colombo', '', '', 'LKR', 100)"
                    )
                )
                conn.execute(
                    text(
                        "INSERT INTO users (id, gym_id, avatar_style, avatar_seed, name, email, "
                        "password_hash, role, phone, is_active, token_version, joined_on) VALUES "
                        "(1, 1, 'notionists', 's1', 'Owner', 'owner@legacy.com', 'x', 'owner', '', 1, 0, '2026-11-01'), "
                        "(2, 1, 'notionists', 's2', 'Coach', 'coach@legacy.com', 'x', 'coach', '', 1, 0, '2026-11-01'), "
                        "(3, 1, 'notionists', 's3', 'Member', 'member@legacy.com', 'x', 'member', '', 1, 0, '2026-11-01')"
                    )
                )
                conn.execute(
                    text(
                        "INSERT INTO payments (id, gym_id, member_id, recorded_by, amount, paid_on, "
                        "period_start, period_end, method, reference) "
                        "VALUES (1, 1, 3, 1, 4900.00, '2026-11-15', '2026-11-01', '2026-11-30', 'Cash', 'REF-1')"
                    )
                )
                conn.execute(
                    text(
                        "INSERT INTO attendance (id, member_id, gym_id, visit_date, checked_in_at) "
                        "VALUES (1, 3, 1, '2026-11-15', '2026-11-15 08:00:00')"
                    )
                )
                conn.execute(
                    text(
                        "INSERT INTO workout_plans (id, gym_id, coach_id, member_id, title, category, "
                        "scheduled_date, duration_minutes, notes) "
                        "VALUES (1, 1, 2, 3, 'Legacy Push', 'Strength', '2026-11-15', 45, '')"
                    )
                )
                conn.execute(
                    text(
                        "INSERT INTO exercises (id, workout_plan_id, position, name, sets, reps, "
                        "rest_seconds, instructions) VALUES (1, 1, 1, 'Bench Press', 3, '10', 60, '')"
                    )
                )
                conn.execute(
                    text(
                        "INSERT INTO workout_sessions (id, workout_plan_id, member_id, session_date, completed_at) "
                        "VALUES (1, 1, 3, '2026-11-15', '2026-11-15 09:00:00')"
                    )
                )
                conn.execute(
                    text(
                        "INSERT INTO completed_sets (id, session_id, exercise_id, set_number, actual_reps, weight_kg) "
                        "VALUES (1, 1, 1, 1, 10, 60.0)"
                    )
                )
        finally:
            engine.dispose()

        # Upgrade existing DB to head.
        command.upgrade(cfg, "head")

        engine2 = create_engine(
            f"sqlite:///{db_path}", connect_args={"check_same_thread": False}
        )
        try:
            insp = inspect(engine2)
            self.assertIn("exercise_packs", insp.get_table_names())
            ex_cols = {c["name"] for c in insp.get_columns("exercises")}
            self.assertIn("demo_key", ex_cols)

            with engine2.connect() as conn:
                self.assertEqual(
                    conn.execute(text("SELECT COUNT(*) FROM payments")).scalar_one(), 1
                )
                self.assertEqual(
                    conn.execute(text("SELECT COUNT(*) FROM attendance")).scalar_one(), 1
                )
                self.assertEqual(
                    conn.execute(text("SELECT COUNT(*) FROM workout_plans")).scalar_one(),
                    1,
                )
                self.assertEqual(
                    conn.execute(
                        text("SELECT COUNT(*) FROM completed_sets")
                    ).scalar_one(),
                    1,
                )
        finally:
            engine2.dispose()


if __name__ == "__main__":
    unittest.main()
