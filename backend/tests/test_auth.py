from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient

from app.core.config import get_settings

CREDENTIALS = {"email": "new.user@example.com", "name": "New User", "password": "Password123!"}


def test_register_login_and_me(client: TestClient) -> None:
    registered = client.post("/api/auth/register", json=CREDENTIALS)
    assert registered.status_code == 201
    assert registered.json()["user"]["role"] == "employee"

    login = client.post(
        "/api/auth/login", json={"email": "NEW.user@example.com", "password": "Password123!"}
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "new.user@example.com"
    assert "password" not in me.text


def test_duplicate_email_is_rejected(client: TestClient) -> None:
    assert client.post("/api/auth/register", json=CREDENTIALS).status_code == 201
    assert client.post("/api/auth/register", json=CREDENTIALS).status_code == 409


def test_weak_or_invalid_registration_is_rejected(client: TestClient) -> None:
    assert (
        client.post("/api/auth/register", json={**CREDENTIALS, "password": "short"}).status_code
        == 422
    )
    assert (
        client.post("/api/auth/register", json={**CREDENTIALS, "email": "nope"}).status_code == 422
    )
    too_long = {**CREDENTIALS, "password": "p" * 80}
    assert client.post("/api/auth/register", json=too_long).status_code == 422


def test_wrong_password_and_unknown_user_look_the_same(client: TestClient) -> None:
    client.post("/api/auth/register", json=CREDENTIALS)
    wrong = client.post("/api/auth/login", json={"email": CREDENTIALS["email"], "password": "bad"})
    unknown = client.post("/api/auth/login", json={"email": "who@example.com", "password": "bad"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_protected_routes_need_a_valid_token(client: TestClient) -> None:
    assert client.get("/api/documents").status_code == 401
    assert client.get("/api/documents", headers={"Authorization": "Bearer junk"}).status_code == 401

    settings = get_settings()
    expired = jwt.encode(
        {"sub": "1", "exp": datetime.now(UTC) - timedelta(minutes=1)},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    response = client.get("/api/documents", headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401
    assert "expired" in response.json()["detail"].lower()
    assert response.headers["www-authenticate"] == "Bearer"


def test_token_for_deleted_user_is_rejected(client: TestClient, employee_headers, db) -> None:
    from app.models import User

    db.query(User).delete()
    db.commit()
    assert client.get("/api/auth/me", headers=employee_headers).status_code == 401


def test_registration_can_be_disabled(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "allow_registration", False)
    assert client.post("/api/auth/register", json=CREDENTIALS).status_code == 403


def test_health_endpoints_are_public(client: TestClient) -> None:
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/health/ready").json() == {"status": "ready"}
