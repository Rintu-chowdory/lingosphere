"""Password hashing and JWT helpers.

Passwords use PBKDF2-HMAC-SHA256 with a per-password salt. The iteration count
is stored inside the hash, so old hashes keep working and are transparently
upgraded on the next successful login (see :func:`needs_rehash`).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
from datetime import UTC, datetime, timedelta

import jwt

from .config import get_settings

SCHEME = "pbkdf2_sha256"
ISSUER = "lingosphere"


def _iterations() -> int:
    return get_settings().pbkdf2_iterations


def hash_password(password: str, *, iterations: int | None = None) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    rounds = iterations or _iterations()
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, rounds)
    return "{}${}${}${}".format(
        SCHEME,
        rounds,
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(dk).decode("ascii"),
    )


def _parse(stored: str) -> tuple[str, int, bytes, bytes] | None:
    try:
        scheme, rounds, salt_b64, hash_b64 = stored.split("$")
        return scheme, int(rounds), base64.b64decode(salt_b64), base64.b64decode(hash_b64)
    except (ValueError, TypeError):
        return None


def verify_password(password: str, stored: str) -> bool:
    parsed = _parse(stored)
    if not parsed:
        return False
    scheme, rounds, salt, expected = parsed
    if scheme != SCHEME:
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, rounds)
    return hmac.compare_digest(candidate, expected)


def needs_rehash(stored: str) -> bool:
    """True when a stored hash uses weaker settings than the current policy."""
    parsed = _parse(stored)
    if not parsed:
        return True
    scheme, rounds, _salt, _hash = parsed
    return scheme != SCHEME or rounds < _iterations()


def password_problem(password: str) -> str | None:
    """Return a human-readable problem with the password, or None if it is fine."""
    minimum = get_settings().password_min_length
    if len(password) < minimum:
        return f"Password must be at least {minimum} characters."
    if len(password) > 128:
        return "Password must be at most 128 characters."
    if password.lower() == password and password.upper() == password:
        # No letters at all: numbers/symbols only is almost always a typo.
        return "Password must contain at least one letter."
    return None


def create_access_token(subject: str | int) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(subject),
        "iat": now,
        "nbf": now,
        "exp": now + timedelta(minutes=settings.access_token_ttl_minutes),
        "iss": ISSUER,
        "jti": secrets.token_hex(8),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decode_token(token: str) -> dict | None:
    settings = get_settings()
    try:
        return jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.algorithm],
            issuer=ISSUER,
            options={"require": ["exp", "sub", "iat"]},
        )
    except jwt.PyJWTError:
        return None
