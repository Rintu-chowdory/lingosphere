# LingoSphere

An immersive, multi-language learning platform — leveled courses, interactive practice modules,
progress tracking, personalized recommendations, and a gamified community.

Supports **English, Japanese, Korean, Chinese, Spanish, French, and German** out of the box,
with CEFR-style leveling (Japanese mapped to JLPT N5–N3, Chinese to HSK, Korean to TOPIK).

## Features

| # | Capability | Where |
|---|------------|-------|
| 1 | **Leveled course system** | `Courses` page — browse by language, CEFR/JLPT/HSK/TOPIK levels |
| 2 | **Interactive modules** | `Lesson` player: vocabulary flashcards, grammar quizzes, oral shadowing, listening |
| 3 | **Progress tracking** | `Progress` page: XP, streaks, accuracy, per-skill breakdown, weekly chart |
| 4 | **Registration & login** | JWT auth with PBKDF2-hashed passwords |
| 5 | **Personalized path** | Dashboard prioritizes the learner's weakest skill from real attempt history |
| 6 | **Community & achievements** | Feed with likes/comments + 14 auto-awarded achievements, leaderboard |

The four interactive module types:
- **Vocabulary** — spaced flashcards with text-to-speech pronunciation
- **Grammar** — multiple-choice exercises with explanations
- **Oral shadowing** — browser speech recognition with similarity scoring + normal/slow playback
- **Listening** — synthesized audio with comprehension checks

## Tech stack

- **Backend** — FastAPI, SQLAlchemy, SQLite, PyJWT (Python)
- **Frontend** — React 18, React Router, Vite
- **Serving** — the FastAPI app serves the built SPA and the JSON API from a single origin

## Quick start

The fastest path runs the backend, builds the frontend if needed, and serves everything on
`http://localhost:8000`:

```bash
./run.sh
```

Then open <http://localhost:8000> and sign in with the demo account:
- **Email:** `demo@lingosphere.app`
- **Password:** `demo1234`  (or click **Use demo account**)

### Manual setup

```bash
# Backend
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt email-validator
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000

# Frontend — build once (the backend serves frontend/dist)
cd ../frontend
npm install
npm run build
```

For frontend development with hot reload (proxies `/api` to the backend):

```bash
cd frontend && npm run dev   # http://localhost:5173
```

The SQLite database is created and seeded automatically on first backend start — 7 languages,
9 courses, 23 lessons and 93 activities are inserted idempotently.

## Configuration

Environment variables (see [.env.example](.env.example)):

| Variable | Default | Purpose |
|----------|---------|---------|
| `LINGO_SECRET` | dev value | Secret used to sign JWTs — **set this in production** |
| `LINGO_DB` | `backend/lingo.db` | Path to the SQLite database file |
| `PORT` | `8000` | Port the server listens on |

## Docker

Build and run the whole stack (frontend build + backend) in one image:

```bash
docker build -t lingosphere .
docker run -p 8000:8000 -e LINGO_SECRET=change-me lingosphere
```

## Deploy

A [render.yaml](render.yaml) blueprint is included for [Render](https://render.com):

1. Push this repo to GitHub.
2. In Render: **New → Blueprint**, select the repo.
3. Render builds the `Dockerfile` and exposes a public URL with a health check on `/api/health`.

> The free tier uses an ephemeral filesystem, so the SQLite data resets on each deploy/restart.
> For persistent data, attach a Render disk at `/app/data` or switch to a managed PostgreSQL.

## Project layout

```
backend/
  app/
    main.py            # FastAPI app; serves API + built SPA
    config.py          # env-driven settings
    database.py        # SQLAlchemy engine/session
    models.py          # ORM models
    schemas.py         # Pydantic schemas
    security.py        # password hashing + JWT
    services.py        # XP / streaks / level / achievement logic
    seed.py            # languages, courses, lessons, activities (idempotent)
    routers/           # auth, catalog, learning, progress, recommendations, community
frontend/
  src/
    pages/             # Dashboard, Courses, CourseDetail, Lesson, Progress, ...
    components/        # Layout, UI primitives
    api.js             # API client (attaches JWT)
    speech.js          # text-to-speech + speech recognition helpers
    store.jsx          # auth/session context
Dockerfile             # multi-stage: build SPA, then serve via FastAPI
render.yaml            # Render blueprint
run.sh                 # one-command local start
```

## API overview

All routes are under `/api`. Highlights:

- `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`
- `GET /api/catalog/languages`, `GET /api/catalog/courses`, `GET /api/catalog/courses/{id}`
- `GET /api/learning/lessons/{id}`, `POST /api/learning/attempts`, `POST /api/learning/lessons/{id}/complete`
- `GET /api/progress/*` — summary, weekly XP, per-course completion
- `GET /api/recommendations/*` — next lessons, weakest-skill focus
- `GET/POST /api/community/*` — feed, posts, likes, comments
- `GET /api/health` — health check

## Notes & limitations

- Content is demo material — richest for Japanese; other languages have working but lighter samples.
- Audio uses the browser's built-in Web Speech API, so voice quality/scoring depends on the browser/OS.
- Prototype-level hardening: single SQLite file, no email verification, no rate limiting.
