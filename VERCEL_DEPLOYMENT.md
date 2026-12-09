# AERS Vercel deployment guide

AERS is deployed as **two Vercel projects** from this one GitHub repository. Both projects use Vercel; no Render or Netlify service is required.

> **Safety status:** This repository is still a demonstration prototype. Do not collect real victim identities, phone numbers, medical details, or live GPS reports from the public. The portals currently have no real authentication or server-enforced role permissions, and the facility, vehicle, and route datasets are synthetic. Deployment is for controlled preview/testing only until the blockers in [DEPLOYMENT_STATUS.md](DEPLOYMENT_STATUS.md) are closed.

## 1. Create the database first

Create a PostgreSQL database (the project is configured to use Supabase PostgreSQL, but any compatible PostgreSQL provider can work).

For Supabase:
1. Create a Supabase project.
2. Open Project Settings → Database → Connection string.
3. Use the Session pooler connection string if using a serverless deployment.
4. Add the password and connection string only to the backend Vercel project's environment variables.
5. Do not put a database URL in a `VITE_*` variable or in GitHub.

The backend uses `DATABASE_URL` when present. Local development and tests continue to use SQLite when it is absent. Production startup deliberately fails if `APP_ENV=production` and `DATABASE_URL` is missing.

## 2. Deploy the backend on Vercel

1. Open https://vercel.com/new and import `rishisunny1126-source/aers-promptwars`.
2. Create a project named `aers-api`.
3. Set **Root Directory** to `backend`.
4. Framework should be detected as **FastAPI**. If asked, use the Python runtime.
5. Do not add a custom build command. Vercel detects `index.py` and installs `requirements.txt` from this project root.
6. Add these environment variables for Preview and Production as appropriate:

| Variable | Value |
|---|---|
| `APP_ENV` | `production` |
| `APP_MODE` | `simulation` |
| `DATABASE_URL` | PostgreSQL connection string |
| `CORS_ORIGINS` | Exact frontend origin, e.g. `https://aers-web.vercel.app` |
| `ENABLE_HOSTED_AI` | `true` only when a provider key and supported model are configured |
| `GEMINI_API_KEY` | Optional backend-only secret |
| `GEMINI_MODEL` | Model available to your AI Studio project |
| `GROQ_API_KEY` | Optional backend-only secret |
| `GROQ_MODEL` | Model available to your Groq account |

7. Deploy and verify `https://YOUR-API-PROJECT.vercel.app/api/health`.

The API's routes already include the `/api` prefix. Do not add a second prefix in the backend URL.

## 3. Deploy the frontend on Vercel

1. Import the same GitHub repository again as a separate Vercel project.
2. Name it `aers-web`.
3. Set **Root Directory** to `frontend`.
4. Framework preset: **Vite**.
5. Build command: `npm run build`.
6. Output directory: `dist`.
7. Add the environment variable:

```text
VITE_API_BASE_URL=https://YOUR-API-PROJECT.vercel.app/api
```

8. Deploy. The frontend uses this absolute API base URL in production. During local development it continues to use the Vite `/api` proxy.

After the frontend URL is known, add its exact origin to the backend `CORS_ORIGINS` setting and redeploy the backend.

## 4. Android later

The Capacitor Android app will use the same production API endpoint at build time. When testing through a Capacitor WebView, include the actual Android WebView origin in the backend CORS allowlist (commonly `http://localhost` for Capacitor Android). Keep API keys out of the APK.

## 5. Verification checklist

- [ ] Backend `/api/health` returns JSON.
- [ ] Backend `/api/system/status` reports `postgresql`.
- [ ] Frontend loads over HTTPS.
- [ ] Browser Network tab shows API calls going to the backend project.
- [ ] Browser console has no CORS errors.
- [ ] Test report is persisted across separate requests and cold starts.
- [ ] GitHub Actions SQLite, PostgreSQL, and frontend build jobs pass.

## Important deployment caveats

- The PostgreSQL adapter is covered by CI integration tests; still verify the actual managed database's connection string and network access.
- Database schema creation currently uses idempotent startup DDL. A formal versioned migration system is still required before production use.
- The current API has no production authentication or server-side role-based access control. Admin/responder data and endpoints must not be exposed to real users until this is implemented.
- Add rate limiting, retention/deletion controls, operational monitoring and tested backups before accepting personal incident data.
- The current AI output is an advisory extraction, not medical triage or dispatch authorization. All real actions require trained human review and verified responders/resources.
