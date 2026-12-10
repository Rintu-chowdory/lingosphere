# LingoSphere

An immersive, self-hosted language-learning platform: leveled courses in seven languages,
vocabulary, grammar, listening and shadowing modules, spaced-repetition review, XP and
streaks, achievements and a small community feed.

One FastAPI service serves both the JSON API and the built React single-page app, so the
whole product runs from a single container with a SQLite file.

---

## What's new in 2.0

**Server-authoritative learning**
- Answer keys are no longer shipped to the browser. Grammar and listening items arrive with
  `correct_index`, `answer`, `explanation` and transcripts stripped; the API grades the
  attempt and only then reveals the answer, explanation and transcript.
- XP can no longer be farmed: full points are granted once per item, mastered items give a
  small practice credit, and replaying a completed lesson pays a small bonus instead of the
  full reward.
- Every XP grant is written to an `xp_events` ledger, so today's goal and the weekly chart
  are exact rather than reconstructed from attempts.

**Spaced repetition**
- New `review_cards` table with an SM-2-style scheduler (ease, interval, lapses, mastery).
- New Review page and `GET /api/learning/review`, with a due badge in the navigation and a
  due-count callout on the dashboard.

**Hardening**
- PBKDF2-SHA256 at 600k iterations with transparent rehash of older hashes on login.
- Per-IP sliding-window rate limits on login/register and on community writes.
- Config validation: production refuses to boot with a default or short `LINGO_SECRET`.
- SQLite foreign keys and WAL enabled; the SPA fallback is path-traversal safe.
- Security headers, request IDs, structured logging, `/api/health` with a DB check.
- Account deletion (`DELETE /api/auth/me`) with password confirmation.

**Product and UI**
- Dark mode with system-preference default and a persisted toggle.
- Keyboard-first lessons: `1–4` to answer, `Enter` to check/continue, `Space` to reveal.
- Pagination, editing and deletion in the community feed; optimistic likes.
- Achievement progress bars, level progress ring, exact daily goal, best-streak tracking.
- Accessible forms (labels, autocomplete, focus rings, `aria-pressed`), error boundary,
  toast notifications, skeleton loaders, mobile bottom navigation.
- React 19, React Router 7, Vite 8, Vitest 4, FastAPI 0.167, SQLAlchemy 2.1 (pinned).

---

## Quick start

```bash
./run.sh            # install, build the SPA, serve on http://127.0.0.1:8000
./run.sh --dev      # API on :8000 + Vite dev server on :5173
./run.sh --test     # backend pytest, ruff, frontend vitest
./run.sh --setup    # dependencies only
```

Or with `make`: `make run`, `make dev`, `make test`, `make verify`, `make clean`.

Sign in with the seeded demo account: **demo@lingosphere.app** / **demo1234**
(seeded only outside production, disable with `LINGO_SEED_DEMO=false`).

### Docker

```bash
docker build -t lingosphere .
docker run -p 8000:8000 -e LINGO_SECRET="$(python -c 'import secrets;print(secrets.token_urlsafe(48))')" \
  -v lingo-data:/app/data lingosphere
```

`render.yaml` contains a ready Render blueprint (Docker runtime, 1 GB disk at `/app/data`,
generated secret, health check on `/api/health`).

---

## Configuration

All settings are environment variables; see `.env.example`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `LINGO_SECRET` | dev-only default | JWT signing key, ≥ 32 chars in production |
| `LINGO_ENV` | `development` | `development` / `test` / `production` |
| `LINGO_DB` | `backend/lingo.db` | SQLite path (or `sqlite:///…` URL) |
| `LINGO_CORS_ORIGINS` | same-origin | Comma-separated allowed browser origins |
| `LINGO_SEED_DEMO` | on outside production | Seed demo learner and community |
| `LINGO_TOKEN_TTL_MINUTES` | `43200` | Access token lifetime |
| `LINGO_AUTH_RATE_LIMIT` / `_WINDOW` | `10` / `300s` | Login + register throttle |
| `LINGO_WRITE_RATE_LIMIT` / `_WINDOW` | `60` / `60s` | Community write throttle |
| `LINGO_PBKDF2_ITERATIONS` | `600000` | Password hashing work factor |

---

## How the learning engine works

- **Grading** (`backend/app/services.py: grade_attempt`): grammar and listening compare the
  submitted `choice_index` with the stored key; text answers are normalised and checked
  against `answer` plus an optional `accepted` list; vocabulary and shadowing are
  self-assessed by design.
- **XP**: first correct answer on an item pays full points, later correct answers pay a
  practice credit (20%), wrong answers pay nothing. Finishing a lesson pays
  `reward × score + streak bonus` the first time and a small practice bonus afterwards.
- **Spaced repetition**: a card is created on the first attempt. Correct answers grow the
  interval (`1 → 3 → interval × ease`), wrong answers reset it to one day and lower the
  ease (floor 1.3). Two correct reviews mark the item mastered.
- **Streaks**: one activity per UTC day keeps the streak; a missed day resets it while
  `best_streak` is preserved.

---

## API

Interactive docs: `/api/docs` (OpenAPI at `/api/openapi.json`).

| Area | Endpoints |
| --- | --- |
| Auth | `POST /api/auth/register`, `POST /api/auth/login`, `GET/PATCH/DELETE /api/auth/me` |
| Catalog | `GET /api/languages`, `GET /api/courses` (`language`, `level`, `skill`, `q`), `GET /api/courses/{id}`, `GET /api/lessons/{id}` |
| Enrollment | `GET/POST /api/enrollments`, `PATCH/DELETE /api/enrollments/{id}` |
| Learning | `POST /api/learning/attempt`, `POST /api/learning/lessons/{id}/complete`, `GET /api/learning/review` |
| Progress | `GET /api/progress/dashboard`, `GET /api/progress/courses`, `GET /api/recommendations` |
| Community | `GET/POST /api/community/posts`, `PATCH/DELETE /api/community/posts/{id}`, `POST …/like`, `POST …/comments`, `GET /api/community/leaderboard`, `GET /api/community/achievements` |
| Ops | `GET /api/health` |

---

## Testing

```bash
backend/.venv/bin/python -m pytest     # 101 backend tests
backend/.venv/bin/ruff check backend   # lint
cd frontend && npm test                # 22 frontend tests (Vitest + Testing Library)
cd frontend && npm run build           # production build
```

Backend tests run against a throwaway SQLite database seeded from scratch, and cover
grading, anti-farming XP rules, the SRS scheduler, streaks, achievements, pagination,
rate limiting, answer-key withholding and SPA path-traversal protection.

---

## Project layout

```
backend/app/
  config.py        env-driven settings + production validation
  security.py      PBKDF2 hashing, JWT issue/verify, password policy
  ratelimit.py     sliding-window limiter (limits.py wires it to routes)
  models.py        SQLAlchemy models incl. ReviewCard and XpEvent
  services.py      XP, streaks, achievements, grading, SRS
  viewutils.py     response shaping; withholds answer keys
  routers/         auth, catalog, learning, progress, recommendations, community
  seed.py          idempotent content + demo data seeding
backend/tests/     pytest suite
frontend/src/
  api.js           typed-ish API client with structured errors
  components/      layout, UI primitives, lesson modules, toasts, error boundary
  pages/           dashboard, courses, lesson, review, progress, achievements, community, profile
dashboard/         standalone "Control Tower" static page for repo/service status
```

---

## Notes and limitations

- SQLite is the only supported store. Sessions are signed JWTs, so horizontal scaling needs
  a shared database and a shared `LINGO_SECRET`.
- Rate limits are per process, in memory; behind multiple workers use a shared limiter.
- Listening modules use the browser's speech synthesis for playback, so a client can read
  the spoken text even though the transcript is withheld from the API.
- No email verification or password reset yet; accounts are created with email + password.
