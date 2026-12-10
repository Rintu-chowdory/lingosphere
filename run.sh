#!/usr/bin/env bash
# One-command local start for LingoSphere.
#
#   ./run.sh            set up, build the frontend if stale, then serve on $PORT
#   ./run.sh --dev      run the Vite dev server (hot reload) against the API
#   ./run.sh --test     run backend + frontend test suites
#   ./run.sh --setup    install dependencies only
set -euo pipefail
cd "$(dirname "$0")"

PORT="${PORT:-8000}"
PYTHON="${PYTHON:-python3}"
MODE="${1:-serve}"

log() { printf '\033[1;36m▸ %s\033[0m\n' "$*"; }

setup_backend() {
  if [ ! -x backend/.venv/bin/python ]; then
    log "Creating backend virtualenv"
    "$PYTHON" -m venv backend/.venv
  fi
  log "Installing backend dependencies"
  backend/.venv/bin/pip install -q --upgrade pip
  backend/.venv/bin/pip install -q -r backend/requirements-dev.txt
}

setup_frontend() {
  if [ ! -d frontend/node_modules ]; then
    log "Installing frontend dependencies"
    (cd frontend && npm install --legacy-peer-deps --no-audit --no-fund)
  fi
}

build_frontend() {
  local stamp="frontend/dist/index.html"
  if [ ! -f "$stamp" ] || [ -n "$(find frontend/src frontend/index.html frontend/vite.config.js -newer "$stamp" -print -quit 2>/dev/null)" ]; then
    log "Building frontend"
    (cd frontend && npm run build)
  else
    log "Frontend build is up to date"
  fi
}

case "$MODE" in
  --setup)
    setup_backend
    setup_frontend
    ;;
  --test)
    setup_backend
    setup_frontend
    log "Running backend tests"
    backend/.venv/bin/python -m pytest
    log "Linting backend"
    backend/.venv/bin/ruff check backend
    log "Running frontend tests"
    (cd frontend && npm test)
    ;;
  --dev)
    setup_backend
    setup_frontend
    log "API on http://127.0.0.1:8000 · UI on http://127.0.0.1:5173"
    backend/.venv/bin/uvicorn app.main:app --app-dir backend --reload --port 8000 &
    API_PID=$!
    trap 'kill $API_PID 2>/dev/null || true' EXIT
    (cd frontend && npm run dev)
    ;;
  serve|*)
    setup_backend
    setup_frontend
    build_frontend
    log "Serving LingoSphere on http://127.0.0.1:${PORT}"
    cd backend
    exec .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port "${PORT}"
    ;;
esac
