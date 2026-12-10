from __future__ import annotations

from conftest import DEMO_EMAIL, DEMO_PASSWORD, login


def test_health_reports_version_and_database(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["env"] == "test"


def test_security_headers_are_present(client):
    response = client.get("/api/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Request-ID"]


def test_request_id_is_echoed(client):
    response = client.get("/api/health", headers={"x-request-id": "abc123"})
    assert response.headers["X-Request-ID"] == "abc123"


def test_unknown_api_route_returns_json_404(client):
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_static_path_helper_blocks_traversal():
    from app.main import _safe_static_path

    assert _safe_static_path("../../etc/passwd") is None
    assert _safe_static_path("assets/../../../etc/passwd") is None
    assert _safe_static_path("index.html") is not None


def test_spa_never_serves_files_outside_the_build(client):
    response = client.get("/assets/../../../../etc/passwd")
    assert "root:" not in response.text


def test_register_login_and_me(client, new_user):
    headers, payload = new_user("z")
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["username"] == payload["username"]
    assert me.json()["xp"] == 0


def test_register_requires_unique_email(client, new_user):
    _, payload = new_user("dup")
    response = client.post(
        "/api/auth/register",
        json={**payload, "username": "someoneelse", "email": payload["email"]},
    )
    assert response.status_code == 409


def test_register_is_case_insensitive_on_email(client, new_user):
    _, payload = new_user("case")
    response = client.post(
        "/api/auth/register",
        json={**payload, "username": "othercase", "email": payload["email"].upper()},
    )
    assert response.status_code == 409


def test_register_rejects_weak_password(client):
    response = client.post(
        "/api/auth/register",
        json={"email": "weak@example.com", "username": "weakling", "password": "12345678"},
    )
    assert response.status_code == 422
    assert "letter" in response.json()["detail"]


def test_register_rejects_short_password(client):
    response = client.post(
        "/api/auth/register",
        json={"email": "short@example.com", "username": "shorty", "password": "abc"},
    )
    assert response.status_code == 422


def test_login_with_username_or_email(client):
    assert client.post("/api/auth/login", json={"identifier": DEMO_EMAIL, "password": DEMO_PASSWORD}).status_code == 200
    assert client.post("/api/auth/login", json={"identifier": "learner", "password": DEMO_PASSWORD}).status_code == 200
    assert client.post("/api/auth/login", json={"identifier": "LEARNER", "password": DEMO_PASSWORD}).status_code == 200


def test_login_rejects_bad_password(client):
    response = client.post("/api/auth/login", json={"identifier": DEMO_EMAIL, "password": "nope-nope"})
    assert response.status_code == 401


def test_protected_routes_require_a_token(client):
    for path in ("/api/auth/me", "/api/progress/dashboard", "/api/community/posts", "/api/learning/review"):
        assert client.get(path).status_code == 401


def test_invalid_token_is_rejected(client):
    response = client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert response.status_code == 401


def test_login_is_rate_limited(client):
    codes = [
        client.post("/api/auth/login", json={"identifier": DEMO_EMAIL, "password": "wrong"}).status_code
        for _ in range(8)
    ]
    assert 429 in codes
    blocked = client.post("/api/auth/login", json={"identifier": DEMO_EMAIL, "password": "wrong"})
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_profile_update(client, new_user):
    headers, _ = new_user("profile")
    response = client.patch(
        "/api/auth/me", headers=headers, json={"display_name": "Renamed", "bio": "Learning daily", "avatar": "🐙"}
    )
    assert response.status_code == 200
    assert response.json()["display_name"] == "Renamed"
    assert response.json()["avatar"] == "🐙"


def test_delete_account_requires_correct_password(client, new_user):
    headers, payload = new_user("delete")
    assert client.request("DELETE", "/api/auth/me", headers=headers, json={"password": "wrong-pass"}).status_code == 403
    assert client.request("DELETE", "/api/auth/me", headers=headers, json={"password": payload["password"]}).status_code == 204
    assert client.post("/api/auth/login", json={"identifier": payload["email"], "password": payload["password"]}).status_code == 401


def test_demo_account_cannot_be_deleted(client):
    headers = login(client)
    response = client.request("DELETE", "/api/auth/me", headers=headers, json={"password": DEMO_PASSWORD})
    assert response.status_code == 403
