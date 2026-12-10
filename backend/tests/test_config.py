"""Configuration loading and production guard rails."""
from __future__ import annotations

import pytest
from app.config import ConfigError, _load


def _clear(monkeypatch):
    for key in (
        "LINGO_ENV",
        "LINGO_SECRET",
        "LINGO_DB",
        "LINGO_CORS_ORIGINS",
        "LINGO_SEED_DEMO",
        "LINGO_AUTH_RATE_LIMIT",
        "LINGO_TOKEN_TTL_MINUTES",
        "LINGO_PBKDF2_ITERATIONS",
    ):
        monkeypatch.delenv(key, raising=False)


def test_development_allows_the_dev_secret(monkeypatch):
    _clear(monkeypatch)
    settings = _load()
    assert settings.env == "development"
    assert settings.seed_demo is True
    assert settings.is_production is False


def test_production_requires_a_real_secret(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("LINGO_ENV", "production")
    with pytest.raises(ConfigError):
        _load()


def test_production_rejects_the_dev_secret(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("LINGO_ENV", "production")
    monkeypatch.setenv("LINGO_SECRET", "lingo-dev-secret-change-me-in-production")
    with pytest.raises(ConfigError):
        _load()


def test_production_rejects_short_secret(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("LINGO_ENV", "production")
    monkeypatch.setenv("LINGO_SECRET", "short-secret")
    with pytest.raises(ConfigError):
        _load()


def test_production_with_secret_disables_demo_seed(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("LINGO_ENV", "production")
    monkeypatch.setenv("LINGO_SECRET", "x" * 48)
    settings = _load()
    assert settings.is_production is True
    assert settings.seed_demo is False


def test_seed_demo_can_be_forced_on(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("LINGO_ENV", "production")
    monkeypatch.setenv("LINGO_SECRET", "x" * 48)
    monkeypatch.setenv("LINGO_SEED_DEMO", "true")
    assert _load().seed_demo is True


def test_cors_origins_are_parsed(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("LINGO_CORS_ORIGINS", "https://a.example, https://b.example ,")
    origins = _load().cors_origins
    assert origins == ("https://a.example", "https://b.example")


def test_invalid_integer_is_rejected(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("LINGO_AUTH_RATE_LIMIT", "not-a-number")
    with pytest.raises(ConfigError):
        _load()


def test_bad_env_name_is_rejected(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("LINGO_ENV", "prod-ish")
    with pytest.raises(ConfigError):
        _load()
