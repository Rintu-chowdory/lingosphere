# ---- Stage 1: build the React SPA ----
FROM node:20-alpine AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---- Stage 2: serve API + built SPA with FastAPI ----
FROM python:3.12-slim
WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt email-validator

COPY backend/ ./backend/
COPY --from=frontend /app/frontend/dist ./frontend/dist

# Writable directory for the SQLite database (mount a disk here for persistence).
RUN mkdir -p /app/data
ENV LINGO_DB=/app/data/lingo.db
ENV PORT=8000

WORKDIR /app/backend
EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
