# AERS deployment preparation status

## Vercel layout
Deploy the monorepo as two Vercel projects, both using the same GitHub repository:
- Frontend project root directory: `frontend`; framework: Vite; build command: `npm run build`; output directory: `dist`.
- Backend project root directory: `backend`; framework: FastAPI/Python; entrypoint: `index.py`; dependencies: `requirements.txt`.

Set the frontend project's `VITE_API_BASE_URL` to the backend deployment origin ending in `/api`, for example `https://aers-api.example.vercel.app/api`.
Set the backend project's `APP_ENV=production`, `DATABASE_URL` to a managed PostgreSQL connection string, and `CORS_ORIGINS` to the exact frontend origin(s), plus `http://localhost` for Capacitor Android WebView testing when needed. Keep AI keys only in backend environment variables.

## Added in this branch
- Backend PostgreSQL adapter using psycopg 3 while preserving SQLite for local development/tests.
- Production guard refusing to initialize SQLite when `APP_ENV=production` and no PostgreSQL URL is configured.
- Vercel FastAPI entrypoint for the backend project.
- Vite SPA fallback configuration for the frontend project.
- Configurable frontend API origin, exact CORS allowlist, baseline security headers, and production API documentation disabled.
- GitHub Actions checks for backend compilation/tests and frontend production build.

## Critical release blockers — do not expose real incident data yet
1. The current application has no authentication or server-enforced role permissions. Portal selection is only UI navigation. Add authentication, authorization, citizen-owned report access, and department-scoped responder access before public use.
2. Public incident list/detail and mission/resource endpoints currently expose operational data. Protect these endpoints before production.
3. Add request throttling, abuse controls, payload limits, audit trails, data retention/deletion, and verified backup/restore.
4. Run the database migration against a real managed PostgreSQL database and validate all application flows on it; this compatibility adapter is not yet verified against a live Supabase instance.
5. Run the Vercel deployment and smoke tests. Vercel Python Functions are currently documented as Beta; validate limits, cold starts, and region selection.
6. Facilities, vehicles and routing remain synthetic; no real emergency-services or dispatch integration exists.

AERS remains a demonstration system. A successful Vercel build does not make it an operational emergency service.
