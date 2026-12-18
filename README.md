# SpotterX Build, & Startup Runbook

## 1. Environment Configuration (`.env`)
Copy `.env_example` to `.env` at the repository root and set:
- `DATABASE_URL`: PostgreSQL connection URI (e.g. `postgresql+psycopg://USER:PASSWORD@HOST:5432/DBNAME`)
- `DIRECT_URL`: Direct PostgreSQL URI for Alembic DDL migrations (falls back to `DATABASE_URL` if unset)
- `APP_ENV`: `development` or `production`
- `CORS_ORIGINS`: Comma-separated allowed frontend origins (e.g. `http://localhost:4200,http://127.0.0.1:4200`)
- `STORAGE_DRIVER`: `cloudinary` (or `local` for local dev)
- `JWT_SECRET`: Strong random secret (32+ chars)

For isolated local/CI SQLite verification only, set `ALLOW_SQLITE=1` and a `sqlite:///...` URL.


### 2. Clean Database Install
```bash
alembic upgrade head
python -m backend.bootstrap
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
