# AERS
**Autonomous Emergency Response & Supply Chain Intelligence System**  
*Every second matters. Every resource counts.*

AERS is a local-first hackathon prototype for emergency report intake, synthetic resource allocation, mission approval, graph routing and road-closure recovery. It is **not connected to emergency services** and must not be used for real-world dispatch or safety decisions.

## Three dedicated portals

AERS opens with a portal selector for three distinct workspaces:

- **Admin portal:** command overview, incident register, mission approval, resource inventory, fleet registry, event ledger and simulation controls.
- **Rescuer / Department portal:** department mission workspace, mission status and delivery acknowledgement, plus read-only resource status.
- **People / Citizen portal:** emergency report submission with GPS coordinates and requested supplies.

All three portals currently share the demonstration backend and SQLite database. The role selector is a prototype navigation mechanism, **not authentication or production role-based access control**. The responder view is not yet filtered to a real authenticated department, and the citizen portal does not yet provide private report tracking. Implement authentication, authorization, department assignment and citizen-owned report access before any real deployment.

## Architecture
- React + Vite + TypeScript frontend (`frontend/`)
- FastAPI + Pydantic backend (`backend/app/`)
- SQLite local development; Supabase PostgreSQL for the protected Vercel preview
- Deterministic emergency extraction fallback and priority rules
- Transactional stock reservations and explicit mission approval
- NetworkX synthetic road graph; route edges and geometry are labelled simulated
- Open-Meteo live weather integration with cached/unavailable states
- Optional Gemini/Groq structured extraction adapters; hosted inference is disabled unless enabled with a provider key and model

## Requirements
- Python 3.12+
- Node.js 20+ (tested with 22.16.0)
- npm

## Local startup
From the project root, Windows PowerShell can launch both services with `./start_windows.ps1`. The script creates a virtual environment, installs backend dependencies, copies `.env.example` when needed, and opens separate terminal windows. For Linux/macOS use `./start_local.sh`. Manual startup follows:

### Backend
```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env  # Windows: copy .env.example .env
uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

### Frontend (second terminal)
```bash
cd frontend
npm install
npm run dev
```
Open http://127.0.0.1:5173. API docs: http://127.0.0.1:8000/docs.

## Demonstration workflow
1. Open the Citizen portal using the role selector.
2. Submit a synthetic flood report. Adjust the demo coordinates if needed.
3. Enter explicit quantities for drinking water and medical kits; AI suggestions alone never authorize quantities.
4. Open Incidents, select the created incident, then choose **Assess & propose missions**.
5. Open Missions and approve a proposed mission.
6. Open Simulation and apply a closure to an edge used by an active route. The recovery agent attempts a NetworkX replan.
7. Confirm delivery from Missions or the Responder portal. Delivered quantities cannot exceed assigned cargo. Undelivered cargo is treated as returned to its source facility when the simulated responder closes the delivery. This is a simplified demo assumption, not physical proof of return.
8. Inspect Agent activity for persisted execution events.

## API keys and environment setup
The repository includes `.env.example` with clearly marked placeholders for Groq, Gemini and OpenRouteService. The Windows launcher copies it to `.env` on first run. **Do not paste real keys into source files or commit `.env`.**

- **Groq:** implemented as a structured-extraction provider. Configure `GROQ_API_KEY` and `GROQ_MODEL` in `.env`, then set `ENABLE_HOSTED_AI=true`. Until a provider key and model are configured, AERS uses deterministic local extraction. Check current model availability, limits and pricing before use.
- **Gemini:** implemented as the preferred structured-extraction provider when `GEMINI_API_KEY` and `GEMINI_MODEL` are both configured. Groq is used as the next provider when Gemini is not configured.
- **OpenRouteService:** reserved placeholder only; live road routing is not implemented. The displayed route network remains synthetic.
- **Weather:** Open-Meteo is used without an API key when `ENABLE_LIVE_WEATHER=true`; if unavailable, the app returns a cached observation or an explicit unavailable state.

Use only synthetic or non-sensitive test reports with hosted AI. Never send victim names, phone numbers, medical records or other sensitive information to an external model.

## External services
- Open-Meteo Forecast API: live weather when reachable; cached snapshot or explicit unavailable state on failure.
- Leaflet is included in the dependency plan; the command-centre map uses OpenStreetMap tiles with synthetic facility, incident, vehicle and route overlays; synthetic graph routes are not street navigation.
- No OpenRouteService, Nominatim or Overpass integration is enabled in this MVP.

## Known limitations
- Facilities, inventory, vehicles, example incidents and road graph are synthetic and unverified.
- Road graph and route ETAs are illustrative; they are not suitable for real navigation.
- Weather is an area-level forecast, not proof of road flooding or hazard presence.
- The preview uses Vercel SSO protection, but AERS does not yet have application login, per-user RBAC, citizen-owned incident privacy or department-scoped responder authorization. No real dispatch, live fleet telemetry, offline sync, image analysis, voice SOS or real delivery attestation.
- Gemini backup, Nominatim reverse geocoding, Overpass facility discovery and OpenRouteService route acquisition are not implemented in this MVP; their `.env` values are placeholders only.
- OSM map tiles require internet access and must be used under the tile provider usage policy.
- Vehicle movement is deterministic and advances through the Simulation page; it is not real GPS telemetry. Resource capacity uses a simplified one-unit-per-capacity-unit demonstration convention; this is not a validated load-planning model.
- No public deployment is supported by default. Keep the unauthenticated prototype bound to localhost.

## Verification performed in the build environment
- Backend tests: 9 passed.
- Python bytecode compilation: passed.
- Frontend TSX syntax transpilation: passed; full type-check and Vite production build not verified because npm registry DNS resolution failed (`EAI_AGAIN`).
- Uvicorn smoke test: health, dashboard and OpenAPI endpoints responded successfully.

## Tests
```bash
cd backend
pytest -q
```

## Safety
Never submit real victim identities, phone numbers, medical records or other sensitive data to hosted AI. AERS is a software demonstration, not a replacement for local emergency numbers, incident command, professional triage or authorised dispatch systems.


## Multilingual interface

The frontend includes a persistent language selector for English, Telugu (తెలుగు), and Hindi (हिन्दी). The selected language is stored in browser local storage. Citizen emergency submissions include `response_language`; hosted AI is instructed to return the summary and missing-information fields in that language. When hosted AI is unavailable, the deterministic fallback supports a limited set of Telugu and Hindi emergency keywords and returns a localized summary. This is a bounded MVP vocabulary, not a claim of complete multilingual understanding. User-entered emergency descriptions are preserved verbatim.

## First-run checklist (Windows + VS Code)
1. Extract the ZIP to a normal writable folder, for example `C:\Projects\AERS`.
2. Open that folder in VS Code (`File → Open Folder`).
3. Open the integrated terminal and run `Set-ExecutionPolicy -Scope Process Bypass` if PowerShell blocks the launcher.
4. Run `./start_windows.ps1`. The script creates `.env` and `.venv`, installs the backend/frontend dependencies on first run, and opens both services.
5. Open `http://127.0.0.1:5173`; API docs are at `http://127.0.0.1:8000/docs`.
6. To enable Groq later, edit the root `.env` file, replace both Groq placeholders, and set `ENABLE_HOSTED_AI=true`; restart the backend terminal.

If frontend installation fails, open a VS Code terminal in `frontend` and run `npm install`, then `npm run dev`. If backend installation fails, run `python -m pip install -r backend/requirements.txt` from the project root after activating `.venv`.


## Gemini API configuration

Gemini is the preferred hosted AI provider for incident-report extraction. Copy `.env.example` to `.env` in the project root, then replace `PASTE_GEMINI_API_KEY_HERE` with your Google AI Studio API key. Keep the key only in the backend `.env` file; never put it in frontend variables or commit it to Git. The default model is `gemini-3.5-flash-lite`; if it is not enabled for your AI Studio project, set `GEMINI_MODEL` to a model available in your AI Studio model/rate-limit page. The backend calls the Gemini Developer API directly over HTTPS and validates its JSON against the AERS schema. If Gemini is unavailable, configured Groq is tried next; otherwise the deterministic local parser is used. A successful model-list request does not guarantee generateContent permission or quota for a project.


## Android app
See [ANDROID_APP_SETUP.md](ANDROID_APP_SETUP.md) to package AERS as an installable Android app with Capacitor and test phone GPS via ADB reverse.
