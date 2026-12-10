"""Environment-driven configuration.

Every knob is an environment variable so the same image runs in dev, CI and
production. ``LINGO_ENV=production`` turns on strict validation: the app refuses
to boot with a default/short JWT secret or wildcard CORS.
"""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from functools import lru_cache

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = os.path.dirname(BASE_DIR)

DEV_SECRET = "lingo-dev-secret-change-me-in-production"
VALID_ENVS = {"development", "test", "production"}
MIN_PROD_SECRET_LENGTH = 32


class ConfigError(RuntimeError):
    """Raised when the environment is unsafe or inconsistent."""


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int, *, minimum: int | None = None) -> int:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError as exc:  # pragma: no cover - defensive
        raise ConfigError(f"{name} must be an integer, got {raw!r}") from exc
    if minimum is not None and value < minimum:
        raise ConfigError(f"{name} must be >= {minimum}, got {value}")
    return value


def _env_list(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return tuple(part.strip() for part in raw.split(",") if part.strip())


@dataclass(frozen=True)
class Settings:
    env: str
    secret_key: str
    algorithm: str
    access_token_ttl_minutes: int
    db_path: str
    frontend_dist: str
    cors_origins: tuple[str, ...]
    seed_demo: bool
    pbkdf2_iterations: int
    password_min_length: int
    auth_rate_limit: int
    auth_rate_window_seconds: int
    write_rate_limit: int
    write_rate_window_seconds: int
    version: str

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def is_test(self) -> bool:
        return self.env == "test"


def _load() -> Settings:
    env = os.environ.get("LINGO_ENV", "development").strip().lower()
    if env not in VALID_ENVS:
        raise ConfigError(f"LINGO_ENV must be one of {', '.join(sorted(VALID_ENVS))}, got {env!r}")
    is_production = env == "production"
    secret_key = os.environ.get("LINGO_SECRET", "").strip() or DEV_SECRET
    db_path = os.environ.get("LINGO_DB", os.path.join(BASE_DIR, "lingo.db"))
    frontend_dist = os.environ.get("LINGO_FRONTEND_DIST", os.path.join(PROJECT_ROOT, "frontend", "dist"))

    default_origins = ("http://localhost:8000", "http://127.0.0.1:8000", "http://localhost:5173")
    cors_origins = _env_list("LINGO_CORS_ORIGINS", default_origins)

    settings = Settings(
        env=env,
        secret_key=secret_key,
        algorithm="HS256",
        access_token_ttl_minutes=_env_int("LINGO_TOKEN_TTL_MINUTES", 60 * 24 * 30, minimum=1),
        db_path=db_path,
        frontend_dist=frontend_dist,
        cors_origins=cors_origins,
        seed_demo=_env_bool("LINGO_SEED_DEMO", not is_production),
        pbkdf2_iterations=_env_int("LINGO_PBKDF2_ITERATIONS", 600_000, minimum=1_000),
        password_min_length=_env_int("LINGO_PASSWORD_MIN_LENGTH", 8, minimum=6),
        auth_rate_limit=_env_int("LINGO_AUTH_RATE_LIMIT", 10, minimum=1),
        auth_rate_window_seconds=_env_int("LINGO_AUTH_RATE_WINDOW", 300, minimum=1),
        write_rate_limit=_env_int("LINGO_WRITE_RATE_LIMIT", 30, minimum=1),
        write_rate_window_seconds=_env_int("LINGO_WRITE_RATE_WINDOW", 60, minimum=1),
        version="2.0.0",
    )

    if settings.is_production:
        if settings.secret_key == DEV_SECRET or len(settings.secret_key) < MIN_PROD_SECRET_LENGTH:
            raise ConfigError(
                "LINGO_SECRET must be set to a random string of at least "
                f"{MIN_PROD_SECRET_LENGTH} characters when LINGO_ENV=production."
            )
        if "*" in settings.cors_origins:
            raise ConfigError("Wildcard CORS is not allowed when LINGO_ENV=production.")
    return settings


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return _load()


def reset_settings_cache() -> None:
    """Drop the cached settings (used by tests and reload tooling)."""
    get_settings.cache_clear()


def generate_secret() -> str:
    """Convenience for `python -m app.config` — prints a ready-to-use secret."""
    return secrets.token_urlsafe(48)


if __name__ == "__main__":  # pragma: no cover
    print(generate_secret())
