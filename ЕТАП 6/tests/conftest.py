from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from pwdlib import PasswordHash
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.engine import Engine

from app.database import Base, get_db
from app.main import app
from app.models import entities  # noqa: F401
from app.models.entities import User


@pytest.fixture
def db_engine() -> Iterator[Engine]:
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=test_engine)
    yield test_engine
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


@pytest.fixture
def client(db_engine: Engine) -> Iterator[TestClient]:
    testing_session = sessionmaker(
        bind=db_engine,
        autoflush=False,
        autocommit=False,
    )
    with testing_session() as session:
        session.add(
            User(
                email="test-admin@example.com",
                full_name="Test Administrator",
                role="admin",
                password_hash=PasswordHash.recommended().hash("test-admin-password"),
            )
        )
        session.commit()

    def override_get_db():
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        login = test_client.post(
            "/api/v1/auth/login",
            json={
                "email": "test-admin@example.com",
                "password": "test-admin-password",
            },
        )
        assert login.status_code == 200
        test_client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
        yield test_client
    app.dependency_overrides.clear()
