#!/usr/bin/env bash
# One-command local start for LingoSphere.
# Sets up the backend venv, builds the frontend if needed, then serves everything on $PORT.
set -euo pipefail
cd "$(dirname "$0")"

PORT="${PORT:-8000}"

# 1. Backend virtualenv + dependencies
if [ ! -x backend/.venv/bin/uvicorn ]; then
  echo "[run.sh] Creating backend venv and installing dependencies..."
  python3 -m venv backend/.venv
  backend/.venv/bin/pip install -q --upgrade pip
  backend/.venv/bin/pip install -q -r backend/requirements.txt email-validator
fi

# 2. Frontend build (the backend serves frontend/dist)
if [ ! -f frontend/dist/index.html ]; then
  echo "[run.sh] Building frontend..."
  ( cd frontend && npm install && npm run build )
fi

# 3. Serve API + SPA
echo "[run.sh] Starting LingoSphere on http://localhost:${PORT}"
cd backend
exec .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port "${PORT}"
