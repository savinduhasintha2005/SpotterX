# SpotterX Build, Migration & Startup Runbook

## 1. Environment Configuration (`.env`)
Copy `.env_example` to `.env` at the repository root and set:
- `DATABASE_URL`: PostgreSQL connection URI (e.g. `postgresql+psycopg://USER:PASSWORD@HOST:5432/DBNAME`)
- `DIRECT_URL`: Direct PostgreSQL URI for Alembic DDL migrations (falls back to `DATABASE_URL` if unset)
- `APP_ENV`: `development` or `production`
- `CORS_ORIGINS`: Comma-separated allowed frontend origins (e.g. `http://localhost:4200,http://127.0.0.1:4200`)
- `STORAGE_DRIVER`: `cloudinary` (or `local` for local dev)
- `JWT_SECRET`: Strong random secret (32+ chars)

For isolated local/CI SQLite verification only, set `ALLOW_SQLITE=1` and a `sqlite:///...` URL.

## 2. Database Migrations (Alembic)
Single versioned chain located in `backend/migrations/`:
- `0001_baseline_schema` — Core SpotterX tables, foreign keys, indexes, and role/data check constraints.
- `0002_sprint3_exercise_packs` — Adds `exercises.demo_key` (if upgrading from an older schema) and `exercise_packs`.

### Clean Database Install
```bash
alembic upgrade head
python -m backend.bootstrap
```

### Existing Database Upgrade (Pre-Alembic Sprint 1/2 Schema)
If upgrading an existing database that already has Sprint 1/2 tables:
```bash
alembic upgrade head
```
Both `0001_baseline_schema` (`checkfirst=True`) and `0002_sprint3_exercise_packs` preserve existing `workout_plans`, `exercises`, `workout_sessions`, `completed_sets`, `payments`, and `attendance` rows.

Check current migration revision:
```bash
alembic current
```

## 3. Backend Startup & Health Verification
```bash
python -m pip install -r backend/requirements.txt
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```
Verify health endpoints:
- `GET /health` -> `{"status": "ok"}`
- `GET /health/db` -> `{"status": "ok", "database": "connected"}`

## 4. Frontend Production Build
```bash
cd frontend
npm ci
npm run build
```
Output is written to `frontend/dist/Frontend`.
