import asyncio
import logging
import time
from datetime import UTC, datetime
from typing import Any

import httpx

from app.errors import ApiError
from app.schemas.exchange_rates import ExchangeRateResponse

logger = logging.getLogger(__name__)


class ExchangeRateService:
    def __init__(
        self,
        *,
        api_url: str,
        timeout_seconds: float,
        cache_ttl_seconds: int,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_url = api_url.rstrip("/")
        self._timeout_seconds = timeout_seconds
        self._cache_ttl_seconds = cache_ttl_seconds
        self._client = client or httpx.AsyncClient(timeout=timeout_seconds)
        self._owns_client = client is None
        self._cache: dict[str, tuple[float, ExchangeRateResponse]] = {}
        self._lock = asyncio.Lock()

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def get_rates(self, base: str) -> ExchangeRateResponse:
        normalized_base = base.upper()
        now = time.monotonic()
        cached = self._cache.get(normalized_base)
        if cached is not None and cached[0] > now:
            return cached[1]

        async with self._lock:
            now = time.monotonic()
            cached = self._cache.get(normalized_base)
            if cached is not None and cached[0] > now:
                return cached[1]
            return await self._fetch_rates(normalized_base)

    async def _fetch_rates(self, base: str) -> ExchangeRateResponse:
        try:
            response = await self._client.get(f"{self._api_url}/{base}")
            response.raise_for_status()
            payload: Any = response.json()
        except httpx.TimeoutException as exc:
            logger.warning("Exchange rate provider timed out for base %s", base)
            raise ApiError(
                504,
                "Gateway Timeout",
                "Exchange rate provider did not respond in time",
            ) from exc
        except httpx.HTTPStatusError as exc:
            logger.warning(
                "Exchange rate provider returned HTTP %s",
                exc.response.status_code,
            )
            raise ApiError(
                502,
                "Bad Gateway",
                "Exchange rate provider returned an unsuccessful response",
            ) from exc
        except httpx.RequestError as exc:
            logger.warning("Could not reach exchange rate provider: %s", exc)
            raise ApiError(
                502,
                "Bad Gateway",
                "Exchange rate provider is unavailable",
            ) from exc
        except ValueError as exc:
            logger.warning("Exchange rate provider returned invalid JSON")
            raise ApiError(
                502,
                "Bad Gateway",
                "Exchange rate provider returned invalid data",
            ) from exc

        rates = payload.get("rates") if isinstance(payload, dict) else None
        if (
            not isinstance(rates, dict)
            or not rates
            or any(
                not isinstance(code, str)
                or not isinstance(value, (int, float))
                or isinstance(value, bool)
                for code, value in rates.items()
            )
        ):
            raise ApiError(
                502,
                "Bad Gateway",
                "Exchange rate provider returned an invalid rate table",
            )

        result = ExchangeRateResponse(
            base=payload.get("base_code", payload.get("base", base)),
            rates=rates,
            source_updated_at=payload.get("time_last_update_utc"),
            fetched_at=datetime.now(UTC),
        )
        if self._cache_ttl_seconds:
            self._cache[base] = (
                time.monotonic() + self._cache_ttl_seconds,
                result,
            )
        return result
