#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
[ -f .env ] || cp .env.example .env
(cd frontend && npm install)
(uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000) &
BACKEND_PID=$!
trap 'kill "$BACKEND_PID" 2>/dev/null || true' EXIT
(cd frontend && npm run dev)
