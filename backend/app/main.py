from __future__ import annotations

import logging
import os
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from . import seed
from .config import get_settings
from .database import Base, SessionLocal, engine
from .routers import auth, catalog, community, learning, progress, recommendations

logger = logging.getLogger("lingosphere")
logging.basicConfig(level=os.environ.get("LINGO_LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s %(message)s")

DESCRIPTION = """
LingoSphere is a multi-language learning platform: leveled courses (CEFR / JLPT /
HSK / TOPIK), four interactive activity types, spaced-repetition review, XP and
streak tracking, achievements and a learner community.

Authenticate with `POST /api/auth/login`, then send `Authorization: Bearer <token>`.
"""


def _safe_static_path(full_path: str) -> str | None:
    """Resolve a URL path inside the built SPA, refusing traversal attempts."""
    dist = os.path.realpath(get_settings().frontend_dist)
    candidate = os.path.realpath(os.path.join(dist, full_path))
    if candidate != dist and not candidate.startswith(dist + os.sep):
        return None
    return candidate


def create_app() -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        Base.metadata.create_all(bind=engine)
        if settings.env != "test":
            seed.run_seed()
        logger.info("LingoSphere %s ready (env=%s, db=%s)", settings.version, settings.env, settings.db_path)
        yield

    app = FastAPI(
        title="LingoSphere API",
        version=settings.version,
        description=DESCRIPTION,
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def hardening(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(self)"
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        return response

    app.include_router(auth.router)
    app.include_router(catalog.router)
    app.include_router(learning.router)
    app.include_router(progress.router)
    app.include_router(recommendations.router)
    app.include_router(community.router)

    @app.get("/api/health", tags=["system"])
    def health():
        db_ok = True
        try:
            with SessionLocal() as db:
                db.execute(text("SELECT 1"))
        except Exception:  # pragma: no cover - only on a broken database
            db_ok = False
        return {
            "status": "ok" if db_ok else "degraded",
            "service": "LingoSphere",
            "version": settings.version,
            "database": "ok" if db_ok else "unavailable",
            "env": settings.env,
        }

    # ---- Serve the built React SPA ----
    assets_dir = os.path.join(settings.frontend_dist, "assets")
    if os.path.isdir(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse({"detail": "Not Found"}, status_code=404)

        dist = get_settings().frontend_dist
        if full_path:
            candidate = _safe_static_path(full_path)
            if candidate and os.path.isfile(candidate):
                return FileResponse(candidate)

        index = os.path.join(dist, "index.html")
        if os.path.isfile(index):
            return FileResponse(index)
        return JSONResponse(
            {"detail": "Frontend not built. Run `npm install && npm run build` in frontend/."},
            status_code=404,
        )

    return app


app = create_app()
