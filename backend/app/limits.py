"""Shared rate-limiter instances.

Limits come from settings, so tests can tighten them with environment variables
and call :func:`reset_limiters` between cases.
"""
from __future__ import annotations

from fastapi import Request

from .config import get_settings
from .ratelimit import SlidingWindowLimiter, enforce

_auth_limiter: SlidingWindowLimiter | None = None
_write_limiter: SlidingWindowLimiter | None = None


def auth_limiter() -> SlidingWindowLimiter:
    global _auth_limiter
    if _auth_limiter is None:
        settings = get_settings()
        _auth_limiter = SlidingWindowLimiter(settings.auth_rate_limit, settings.auth_rate_window_seconds)
    return _auth_limiter


def write_limiter() -> SlidingWindowLimiter:
    global _write_limiter
    if _write_limiter is None:
        settings = get_settings()
        _write_limiter = SlidingWindowLimiter(settings.write_rate_limit, settings.write_rate_window_seconds)
    return _write_limiter


def reset_limiters() -> None:
    global _auth_limiter, _write_limiter
    _auth_limiter = None
    _write_limiter = None


def limit_auth(request: Request) -> None:
    enforce(auth_limiter(), request, "auth")


def limit_writes(request: Request) -> None:
    enforce(write_limiter(), request, "write")
