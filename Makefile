.PHONY: setup dev run test lint build verify clean

PORT ?= 8000
PY := backend/.venv/bin/python
PIP := backend/.venv/bin/pip

setup: ## install backend + frontend dependencies
	@test -x $(PY) || python3 -m venv backend/.venv
	$(PIP) install -q --upgrade pip
	$(PIP) install -q -r backend/requirements-dev.txt
	cd frontend && npm install --legacy-peer-deps --no-audit --no-fund

dev: setup ## API + Vite dev server with hot reload
	$(PY) -m uvicorn app.main:app --app-dir backend --reload --port 8000 & \
	cd frontend && npm run dev

run: setup build ## build the SPA and serve everything from FastAPI
	cd backend && .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port $(PORT)

test: setup ## backend + frontend test suites
	$(PY) -m pytest
	cd frontend && npm test

lint: setup ## ruff + frontend build type/JSX sanity
	$(PY) -m ruff check backend
	cd frontend && npm run build

build: ## production frontend build
	cd frontend && npm run build

verify: test lint ## everything CI would run

clean: ## remove build artifacts and caches
	rm -rf frontend/dist frontend/node_modules backend/.venv .pytest_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
