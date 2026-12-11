import asyncio
from urllib.parse import parse_qs, urlparse

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_oauth_http_client
from app.config import settings
from app.main import RequestBodyLimitMiddleware, app
from app.models.entities import User


def test_google_oauth_authorization_code_login_and_single_use_state(
    client,
    db_engine,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "google_oauth_client_id", "test-client-id")
    monkeypatch.setattr(settings, "google_oauth_client_secret", "test-client-secret")
    monkeypatch.setattr(
        settings,
        "google_oauth_redirect_uri",
        "http://testserver/api/v1/auth/oauth/google/callback",
    )

    def handle_provider_request(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/token"):
            assert b"test-client-secret" in request.content
            return httpx.Response(200, json={"access_token": "provider-access"})
        if request.url.path.endswith("/userinfo"):
            assert request.headers["Authorization"] == "Bearer provider-access"
            return httpx.Response(
                200,
                json={
                    "sub": "google-user-001",
                    "email": "oauth-user@example.com",
                    "email_verified": True,
                    "name": "OAuth User",
                },
            )
        return httpx.Response(404)

    provider_client = httpx.AsyncClient(
        transport=httpx.MockTransport(handle_provider_request)
    )
    app.dependency_overrides[get_oauth_http_client] = lambda: provider_client
    try:
        start = client.get("/api/v1/auth/oauth/google/start")
        assert start.status_code == 200
        authorization_url = start.json()["authorization_url"]
        query = parse_qs(urlparse(authorization_url).query)
        state = query["state"][0]
        assert query["client_id"] == ["test-client-id"]
        assert query["response_type"] == ["code"]
        assert "test-client-secret" not in authorization_url

        callback = client.get(
            "/api/v1/auth/oauth/google/callback",
            params={"code": "one-time-code", "state": state},
        )
        assert callback.status_code == 200
        tokens = callback.json()
        profile = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        assert profile.status_code == 200
        assert profile.json()["email"] == "oauth-user@example.com"
        assert profile.json()["role"] == "client"

        replay = client.get(
            "/api/v1/auth/oauth/google/callback",
            params={"code": "one-time-code", "state": state},
        )
        assert replay.status_code == 400

        second_start = client.get("/api/v1/auth/oauth/google/start")
        second_state = parse_qs(
            urlparse(second_start.json()["authorization_url"]).query
        )["state"][0]
        second_callback = client.get(
            "/api/v1/auth/oauth/google/callback",
            params={"code": "another-code", "state": second_state},
        )
        assert second_callback.status_code == 200
        with Session(db_engine) as db:
            assert (
                db.scalar(
                    select(func.count())
                    .select_from(User)
                    .where(User.email == "oauth-user@example.com")
                )
                == 1
            )
    finally:
        app.dependency_overrides.pop(get_oauth_http_client, None)
        asyncio.run(provider_client.aclose())


def test_oauth_requires_config_and_rejects_unverified_email(
    client,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "google_oauth_client_id", None)
    monkeypatch.setattr(settings, "google_oauth_client_secret", None)
    monkeypatch.setattr(settings, "google_oauth_redirect_uri", None)
    assert client.get("/api/v1/auth/oauth/google/start").status_code == 503

    monkeypatch.setattr(settings, "google_oauth_client_id", "test-client-id")
    monkeypatch.setattr(settings, "google_oauth_client_secret", "test-client-secret")
    monkeypatch.setattr(
        settings,
        "google_oauth_redirect_uri",
        "http://testserver/api/v1/auth/oauth/google/callback",
    )

    def handle_provider_request(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "provider-access"})
        return httpx.Response(
            200,
            json={
                "sub": "unverified-user",
                "email": "unverified@example.com",
                "email_verified": False,
            },
        )

    provider_client = httpx.AsyncClient(
        transport=httpx.MockTransport(handle_provider_request)
    )
    app.dependency_overrides[get_oauth_http_client] = lambda: provider_client
    try:
        start = client.get("/api/v1/auth/oauth/google/start")
        state = parse_qs(urlparse(start.json()["authorization_url"]).query)["state"][0]
        callback = client.get(
            "/api/v1/auth/oauth/google/callback",
            params={"code": "provider-code", "state": state},
        )
        assert callback.status_code == 401
    finally:
        app.dependency_overrides.pop(get_oauth_http_client, None)
        asyncio.run(provider_client.aclose())


def test_oversized_request_body_and_mass_assignment_are_rejected(
    client,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "max_request_body_bytes", 64)
    oversized = client.post(
        "/api/v1/auth/register",
        json={
            "email": "large@example.com",
            "full_name": "A" * 100,
            "password": "valid-password-123",
        },
    )
    sent_messages = []

    async def receive():
        return next(
            request_messages,
            {"type": "http.request", "body": b"", "more_body": False},
        )

    async def send(message):
        sent_messages.append(message)

    async def downstream(_scope, downstream_receive, _send):
        await downstream_receive()
        await downstream_receive()

    request_messages = iter(
        [
            {"type": "http.request", "body": b"a" * 40, "more_body": True},
            {"type": "http.request", "body": b"b" * 40, "more_body": False},
        ]
    )
    scope = {
        "type": "http",
        "path": "/api/v1/auth/register",
        "headers": [],
    }
    asyncio.run(RequestBodyLimitMiddleware(downstream)(scope, receive, send))
    monkeypatch.setattr(settings, "max_request_body_bytes", 6 * 1024 * 1024)
    role_escalation = client.post(
        "/api/v1/auth/register",
        json={
            "email": "mass-assignment@example.com",
            "full_name": "Invalid Admin",
            "password": "valid-password-123",
            "role": "admin",
        },
    )

    assert oversized.status_code == 413
    assert oversized.headers["content-type"].startswith("application/problem+json")
    response_start = next(
        message for message in sent_messages if message["type"] == "http.response.start"
    )
    assert response_start["status"] == 413
    assert role_escalation.status_code == 422
