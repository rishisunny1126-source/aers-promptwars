# AERS Architecture

## Runtime topology

```text
Vercel-protected React/Vite client
              |
        same-origin /api
              |
      Vercel Node API proxy
      (server-side bypass secret)
              |
        protected FastAPI
              |
    Supabase PostgreSQL / SQLite
              |
       deterministic domain engine
       /         |          \
 inventory   synthetic   mission state
 allocation  road graph   and audit events
              |
      optional hosted AI adapters
       (Gemini / Groq, server-side)
```

The browser never receives the database credential or the Vercel deployment-protection bypass secret. Local development can continue to use SQLite; the deployed preview requires PostgreSQL.

## Backend module boundaries

| Module | Responsibility |
|---|---|
| `app/config.py` | Typed environment parsing, feature flags, database and CORS settings |
| `app/schemas.py` | Pydantic input validation and AI response contracts |
| `app/ai.py` | Gemini and Groq adapters; untrusted report text is treated as data |
| `app/db.py` | SQLite/PostgreSQL compatibility layer, schema initialization and connection lifecycle |
| `app/engine.py` | Deterministic extraction, priority, seed data and graph routing |
| `app/security.py` | Request-body limits, database-backed throttling and security headers |
| `app/main.py` | FastAPI app composition and HTTP route handlers |

The frontend proxy is in `frontend/api/[...path].js`. Browser code only calls the same-origin `/api` path; the Vercel function forwards traffic to the protected API and adds the server-side bypass header.

## Trust boundaries and input handling

- Browser submissions are untrusted. Pydantic request schemas reject unknown fields, constrain enums, enforce ranges and bound collection sizes.
- Mutating requests must use JSON and are capped at 64 KiB before they reach route handlers.
- SQL values use bound parameters. Dynamic SQL identifiers are restricted to application-owned table names or fixed allowlists.
- React renders user-provided text as text nodes; do not add unsanitized `dangerouslySetInnerHTML`.
- The hosted model receives the report narrative only when a provider key/model is configured and hosted AI is enabled. Prompt text explicitly says the report is untrusted and must not override system instructions.
- Hosted model output is validated against Pydantic response models. Invalid output falls back to deterministic extraction.
- Inventory, allocation, route graph and mission state are controlled by backend code, not by the LLM.
- All facilities, stock, vehicles, road nodes and example incidents are synthetic and unverified.

## Request security controls

- Vercel Authentication protects both preview projects.
- The same-origin proxy checks the Origin on state-changing requests and keeps the deployment-protection bypass secret server-side.
- The Vercel edge client IP is passed to the API and hashed before it is used as a rate-limit/audit identifier.
- Fixed-window limits are shared through PostgreSQL, so multiple serverless instances use the same counters: 600 general requests/minute, 60 writes/minute, 10 incident submissions/minute and 60 weather requests/minute.
- Rate-limited requests return HTTP 429 with a Retry-After header and create a privacy-preserving audit event.
- Restrictive CSP, frame, MIME-sniffing, referrer, permissions and transport-security headers are applied to frontend/API responses.
- Supabase RLS is enabled on application tables. The backend runtime role has application policies for server-side operations. These policies are not per-user authorization.

## Allocation invariants

- SQLite foreign keys and CHECK constraints protect inventory quantities.
- Reservation uses `BEGIN IMMEDIATE` to serialize allocation transactions.
- Only available vehicles without an active mission can be reserved.
- Vehicle class is checked against the resource type for boats and ambulances.
- The MVP capacity convention is one resource unit per vehicle capacity unit; it is intentionally approximate.
- Allocation ranks candidate warehouses by graph route ETA, then available stock. It is greedy, not globally optimal.
- Delivery confirmation is unique per mission. Delivered stock is deducted; undelivered cargo is assumed returned in the demo.

## Routing and recovery

- The graph is a compact, synthetic Vijayawada-area topology.
- Each graph edge has distance and estimated minutes.
- Active road closures remove the edge from the graph.
- Route revisions are persisted with geometry, distance, duration and source.
- If a closure leaves no path, the mission becomes BLOCKED and is exposed for operator review.
- Replan is from the vehicle's current graph position to the incident destination.
- Routes are not suitable for navigation or real emergency dispatch.

## Remaining production work

- Application login, password recovery, session lifecycle, MFA and server-enforced role-based access control.
- Citizen ownership and responder department scoping, with matching row-level database policies.
- Complete actor/action audit records, retention/deletion workflows and verified backup/restore.
- Dependency vulnerability review, security testing, monitoring and incident response procedures.
- Real facilities, fleet, road-network, weather-hazard and emergency-provider integrations with verified data provenance.

AERS remains a demonstration system. Never submit real victim identity, medical, contact or precise live-location data to this preview. A successful build does not make it an operational emergency service.
