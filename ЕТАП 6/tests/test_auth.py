from sqlalchemy import select
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from app.models.entities import RefreshToken, User

EMAIL = "jwt-user@example.com"
PASSWORD = "correct horse battery staple"


def register_user(client: TestClient) -> dict:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": EMAIL,
            "full_name": "JWT User",
            "password": PASSWORD,
        },
    )
    assert response.status_code == 201
    return response.json()


def test_registration_hashes_password_and_login_issues_token_pair(
    client: TestClient,
    db_engine,
) -> None:
    user_response = register_user(client)
    assert "password_hash" not in user_response

    with Session(db_engine) as db:
        user = db.scalar(select(User).where(User.email == EMAIL))
        assert user is not None
        assert user.password_hash is not None
        assert user.password_hash.startswith("$argon2id$")
        assert user.password_hash != PASSWORD

    failed_login = client.post(
        "/api/v1/auth/login",
        json={"email": EMAIL, "password": "wrong password"},
    )
    assert failed_login.status_code == 401

    response = client.post(
        "/api/v1/auth/login",
        json={"email": EMAIL, "password": PASSWORD},
    )
    assert response.status_code == 200
    tokens = response.json()
    assert tokens["token_type"] == "bearer"
    assert tokens["access_token"] != tokens["refresh_token"]

    profile = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert profile.status_code == 200
    assert profile.json()["email"] == EMAIL


def test_refresh_rotates_tokens_and_logout_revokes_refresh_token(
    client: TestClient,
    db_engine,
) -> None:
    register_user(client)
    login = client.post(
        "/api/v1/auth/login",
        json={"email": EMAIL, "password": PASSWORD},
    )
    old_tokens = login.json()

    refresh = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": old_tokens["refresh_token"]},
    )
    assert refresh.status_code == 200
    new_tokens = refresh.json()
    assert new_tokens["refresh_token"] != old_tokens["refresh_token"]

    replay = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": old_tokens["refresh_token"]},
    )
    assert replay.status_code == 401

    with Session(db_engine) as db:
        user = db.scalar(select(User).where(User.email == EMAIL))
        assert user is not None
        token_records = list(
            db.scalars(
                select(RefreshToken).where(RefreshToken.user_id == user.id)
            ).all()
        )
        assert len(token_records) == 2
        assert sum(record.revoked_at is not None for record in token_records) == 1

    logout = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert logout.status_code == 204
    revoked_replay = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert revoked_replay.status_code == 401


def test_invalid_or_missing_access_token_is_unauthorized(client: TestClient) -> None:
    missing = client.get("/api/v1/auth/me", headers={"Authorization": ""})
    invalid = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-jwt"},
    )

    assert missing.status_code == 401
    assert invalid.status_code == 401


def test_registration_validates_password_and_rejects_duplicate_email(
    client: TestClient,
) -> None:
    short_password = client.post(
        "/api/v1/auth/register",
        json={
            "email": EMAIL,
            "full_name": "Too Short",
            "password": "short",
        },
    )
    assert short_password.status_code == 422

    register_user(client)
    duplicate = client.post(
        "/api/v1/auth/register",
        json={
            "email": EMAIL,
            "full_name": "Duplicate",
            "password": PASSWORD,
        },
    )
    assert duplicate.status_code == 409


def test_production_settings_require_a_non_default_jwt_secret(
    monkeypatch,
) -> None:
    from pydantic import ValidationError

    from app.config import Settings

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    monkeypatch.setenv("DATABASE_URL", "sqlite://")

    try:
        Settings(_env_file=None)
    except ValidationError:
        pass
    else:
        raise AssertionError("Production accepted the development JWT secret")
