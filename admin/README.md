# SpotterX Platform Admin

Run the SpotterX API on port 8000. Include `http://localhost:4300` in `CORS_ORIGINS` if your local API configuration sets an explicit list. For a new database, follow the [startup runbook](../STARTUP_AND_MIGRATIONS.md) and create a platform administrator with `python -m backend.bootstrap --email YOUR_ADMIN_EMAIL`.

From the repository root, start the admin frontend in a separate terminal.

```bash
cd admin
npm ci
npm start
```

Open [Platform Admin sign-in](http://localhost:4300/admin/login). The gym frontend runs separately under `frontend/` on port 4200.

## Local demo

Run `python -m backend.demo` from the repository root using an environment with the backend dependencies installed. In `admin/`, run `npm start -- --proxy-config proxy.demo.conf.json`. Sign in with `admin@example.com` and `SpotterXDemo123`. The demo uses a temporary database.

## Build

Run `npm run build` in `admin/`. Deploy `dist/admin/browser` to the admin origin and serve `index.html` for client-side routes. Proxy `/api/` to the SpotterX backend on the same origin. Set the gym frontend URL in `src/environment.ts` before building so the gym registration link reaches the correct deployment.

The admin app shares authentication, profile UI, models, and brand assets with `frontend/`. Build from a full repository checkout. The admin build installs its own dependencies with `npm ci`.
