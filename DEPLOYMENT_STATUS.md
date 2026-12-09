# AERS deployment and security status

## Deployment topology

AERS uses two Vercel projects connected to this repository:

| Project | Root directory | Framework | Purpose |
|---|---|---|---|
| `aers-web` | `frontend` | Vite | Protected React application and same-origin API proxy |
| `aers-api` | `backend` | FastAPI | Protected REST API and PostgreSQL access |

Both preview projects use Vercel Authentication. The frontend calls `/api` on its own origin. A server-side Vercel function forwards API requests to the protected backend using a sensitive environment variable; that bypass credential is never placed in the browser bundle.

The backend uses Supabase PostgreSQL through the transaction pooler. The application connection uses a dedicated `aers_runtime` login role rather than the database owner. Keep `DATABASE_URL`, `AERS_API_BYPASS_SECRET`, and any AI provider keys out of source control and browser-visible environment variables.

## Current code structure

- `backend/app/config.py`: environment parsing and application settings.
- `backend/app/db.py`: SQLite development adapter, PostgreSQL compatibility adapter, and schema initialization.
- `backend/app/schemas.py`: validated API request and AI response models.
- `backend/app/ai.py`: Gemini and Groq structured-extraction adapters.
- `backend/app/engine.py`: deterministic domain logic, synthetic graph routing, inventory allocation and seed data.
- `backend/app/security.py`: request-size enforcement, persistent rate limits, privacy-preserving IP hashes and security headers.
- `backend/app/main.py`: FastAPI application composition and route handlers.
- `frontend/api/[...path].js`: same-origin, same-site checked server-side API proxy.
- `frontend/src/`: React/Vite client application.

## Security controls implemented in this branch

- Vercel Authentication protects both preview projects.
- The frontend API proxy keeps the backend automation-bypass credential server-side and applies an Origin check to mutating requests.
- The proxy forwards Vercel's edge-provided client IP so API throttles are not keyed to the shared serverless-function egress address.
- API write requests are limited to 64 KiB and must use JSON.
- Pydantic request models reject unknown fields, constrain enums and validate numeric ranges.
- Persistent database-backed fixed-window rate limits are applied by client IP: 600 general requests/minute, 60 write requests/minute, 10 new incident submissions/minute and 60 weather requests/minute.
- Throttled requests are recorded in `audit_log` using a one-way IP hash; raw IP addresses are not stored there.
- SQL values are passed as bound parameters. Dynamic SQL fragments are limited to server-defined table names and fixed allowlists.
- API and frontend responses receive restrictive browser security headers; the frontend also has a Content Security Policy.
- Supabase RLS is enabled for the application tables. The backend runtime role has the policies needed for server-side operation; these policies are not per-user authorization.

## What is not implemented yet

**This deployment is still a controlled demonstration, not a production emergency-response service.**

1. **Application authentication and authorization are not implemented.** The portal selector is navigation, not a login system. Vercel SSO only controls access to these protected preview deployments; it does not provide citizen, admin or responder accounts inside AERS.
2. **There is no server-enforced role or ownership model.** After passing Vercel preview access, the current shared API does not distinguish citizen-owned incidents, department-scoped responders or administrators. Do not accept real incident, medical, contact or live-location data.
3. **The audit log is partial.** It currently records rate-limit events; it is not a complete actor/action audit trail for all reads and writes.
4. **Operational security controls remain incomplete.** Add tested data retention and deletion, backup/restore procedures, alerting, incident response, secrets rotation, and a reviewed dependency remediation plan before production.
5. **Security testing is still in progress.** CI must pass SQLite and PostgreSQL backend tests plus the frontend production build after the latest changes. The npm build has reported dependency vulnerabilities that need triage; do not run blind force-upgrades.
6. **The operational dataset is synthetic.** Facilities, inventory, vehicles, road graph, routes and sample incidents are illustrative and unverified. No real emergency-service, dispatch, ambulance or rescue-provider integration exists.

Brevo SMTP and application login screens are intentionally deferred in this phase. They must be added together with a real authentication and authorization design, not as a UI-only login form.

## Release rule

Keep both Vercel projects protected and the pull request unmerged until authentication/RBAC, private report access, operational audit, backup/restore, dependency review and end-to-end security testing are complete. A successful deployment build does not make AERS suitable for live emergency dispatch.
