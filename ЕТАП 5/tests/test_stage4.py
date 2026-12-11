import asyncio
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.api.dependencies import get_exchange_rate_service
from app.errors import ApiError
from app.main import app
from app.schemas.exchange_rates import ExchangeRateResponse
from app.services.exchange_rate_service import ExchangeRateService


def create_booking(client: TestClient) -> int:
    user = client.post(
        "/api/v1/users",
        json={"email": "stage4@example.com", "full_name": "Stage Four User"},
    ).json()
    resource = client.post(
        "/api/v1/resources",
        json={
            "owner_id": user["id"],
            "name": "Stage Four Room",
            "resource_type": "meeting_room",
            "hourly_price": "25.00",
        },
    ).json()
    booking = client.post(
        "/api/v1/bookings",
        json={
            "resource_id": resource["id"],
            "client_id": user["id"],
            "start_at": "2027-01-15T10:00:00",
            "end_at": "2027-01-15T11:00:00",
        },
    )
    assert booking.status_code == 201
    return booking.json()["id"]


def test_reminder_is_accepted_before_background_work_finishes(
    client: TestClient,
) -> None:
    booking_id = create_booking(client)
    manager = client.app.state.notification_task_manager
    manager.processing_delay_seconds = 0.3

    started = time.perf_counter()
    response = client.post(f"/api/v1/bookings/{booking_id}/reminders")
    elapsed = time.perf_counter() - started

    assert response.status_code == 202
    task = response.json()
    assert task["task_type"] == "booking_reminder"
    assert task["status"] in {"queued", "running"}
    assert elapsed < 0.25

    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        current = client.get(f"/api/v1/tasks/{task['id']}")
        assert current.status_code == 200
        task = current.json()
        if task["status"] == "completed":
            break
        time.sleep(0.02)

    assert task["status"] == "completed"
    assert task["result"]["booking_id"] == booking_id
    assert "Stage Four Room" in task["result"]["message"]


def test_reminder_for_missing_booking_returns_problem_details(
    client: TestClient,
) -> None:
    response = client.post("/api/v1/bookings/999999/reminders")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")


def test_exchange_rate_service_caches_successful_response() -> None:
    request_count = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal request_count
        request_count += 1
        assert request.url.path.endswith("/USD")
        return httpx.Response(
            200,
            json={
                "base_code": "USD",
                "rates": {"USD": 1, "EUR": 0.92},
                "time_last_update_utc": "Fri, 11 Dec 2026 00:00:00 +0000",
            },
        )

    async def scenario() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            service = ExchangeRateService(
                api_url="https://rates.example.test/v1",
                timeout_seconds=0.2,
                cache_ttl_seconds=60,
                client=client,
            )
            first = await service.get_rates("usd")
            second = await service.get_rates("USD")
            assert first == second
            assert second.rates["EUR"] == 0.92

    asyncio.run(scenario())
    assert request_count == 1


def test_exchange_rate_provider_timeout_is_reported() -> None:
    async def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("provider timed out")

    async def scenario() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            service = ExchangeRateService(
                api_url="https://rates.example.test/v1",
                timeout_seconds=0.1,
                cache_ttl_seconds=60,
                client=client,
            )
            with pytest.raises(ApiError) as error:
                await service.get_rates("USD")
            assert error.value.status_code == 504

    asyncio.run(scenario())


def test_exchange_rate_provider_errors_are_reported() -> None:
    async def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"message": "unavailable"})

    async def scenario() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            service = ExchangeRateService(
                api_url="https://rates.example.test/v1",
                timeout_seconds=0.1,
                cache_ttl_seconds=60,
                client=client,
            )
            with pytest.raises(ApiError) as error:
                await service.get_rates("USD")
            assert error.value.status_code == 502

    asyncio.run(scenario())


def test_exchange_rates_endpoint_uses_external_service(
    client: TestClient,
) -> None:
    class StubExchangeRateService:
        async def get_rates(self, base: str) -> ExchangeRateResponse:
            return ExchangeRateResponse(
                base=base.upper(),
                rates={"USD": 1.0, "UAH": 41.0},
                source_updated_at=None,
                fetched_at="2026-12-11T00:00:00Z",
            )

    app.dependency_overrides[get_exchange_rate_service] = (
        lambda: StubExchangeRateService()
    )
    response = client.get("/api/v1/exchange-rates/usd")

    assert response.status_code == 200
    assert response.json()["base"] == "USD"
    assert response.json()["rates"]["UAH"] == 41.0
    app.dependency_overrides.pop(get_exchange_rate_service, None)


def test_booking_index_improves_query_plan(db_engine: Engine) -> None:
    query = text(
        """
        SELECT id, resource_id, status, start_at
        FROM bookings
        WHERE resource_id = :resource_id AND status = :status
        ORDER BY start_at, id
        LIMIT 20
        """
    )
    parameters = {"resource_id": 1, "status": "confirmed"}

    with db_engine.begin() as connection:
        connection.execute(text("DROP INDEX ix_bookings_resource_status_start_at"))
        before = [
            row[3]
            for row in connection.execute(
                text("EXPLAIN QUERY PLAN " + query.text),
                parameters,
            )
        ]
        connection.execute(
            text(
                "CREATE INDEX ix_bookings_resource_status_start_at "
                "ON bookings(resource_id, status, start_at, id)"
            )
        )
        after = [
            row[3]
            for row in connection.execute(
                text("EXPLAIN QUERY PLAN " + query.text),
                parameters,
            )
        ]

    assert before
    assert any("ix_bookings_resource_status_start_at" in detail for detail in after)
    assert not any("TEMP B-TREE" in detail for detail in after)


def test_environment_configuration_has_safe_defaults(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "test-only-secret-that-is-long-enough-for-production-settings",
    )

    from app.config import Settings

    config = Settings(_env_file=None)
    assert config.app_env == "production"
    assert config.external_api_timeout_seconds > 0
    assert config.exchange_rate_cache_ttl_seconds >= 0
