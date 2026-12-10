"""Test configuration.

The environment must be prepared *before* the app package is imported, because
settings and the SQLAlchemy engine are created at import time.
"""
from __future__ import annotations

import os
import tempfile

_TMP = tempfile.mkdtemp(prefix="lingosphere-tests-")
os.environ["LINGO_ENV"] = "test"
os.environ["LINGO_DB"] = os.path.join(_TMP, "test.db")
os.environ["LINGO_PBKDF2_ITERATIONS"] = "1000"  # keep the suite fast
os.environ["LINGO_SEED_DEMO"] = "true"
os.environ["LINGO_AUTH_RATE_LIMIT"] = "6"
os.environ["LINGO_AUTH_RATE_WINDOW"] = "60"
os.environ["LINGO_WRITE_RATE_LIMIT"] = "200"
os.environ["LINGO_WRITE_RATE_WINDOW"] = "60"
os.environ["LINGO_CORS_ORIGINS"] = "http://testserver"

import pytest  # noqa: E402
from app import seed  # noqa: E402
from app.database import Base, engine  # noqa: E402
from app.limits import reset_limiters  # noqa: E402
from app.main import app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

DEMO_EMAIL = "demo@lingosphere.app"
DEMO_PASSWORD = "demo1234"


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    seed.run_seed()
    reset_limiters()
    with TestClient(app) as test_client:
        yield test_client
    reset_limiters()


def login(client: TestClient, identifier: str = DEMO_EMAIL, password: str = DEMO_PASSWORD) -> dict[str, str]:
    response = client.post("/api/auth/login", json={"identifier": identifier, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


@pytest.fixture()
def auth(client):
    return login(client)


@pytest.fixture()
def new_user(client):
    """Register a throwaway learner and return (headers, credentials)."""

    def _create(suffix: str = "a", password: str = "supersecret1"):
        payload = {
            "email": f"learner{suffix}@example.com",
            "username": f"learner{suffix}",
            "password": password,
            "display_name": f"Learner {suffix}",
        }
        response = client.post("/api/auth/register", json=payload)
        assert response.status_code == 201, response.text
        body = response.json()
        return {"Authorization": f"Bearer {body['token']}"}, payload

    return _create
