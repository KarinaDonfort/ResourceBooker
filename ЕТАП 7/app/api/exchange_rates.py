from fastapi import APIRouter, Depends, Path

from app.api.dependencies import get_exchange_rate_service
from app.schemas.exchange_rates import ExchangeRateResponse
from app.services.exchange_rate_service import ExchangeRateService

router = APIRouter(prefix="/api/v1/exchange-rates", tags=["external integrations"])


@router.get(
    "/{base}",
    response_model=ExchangeRateResponse,
    summary="Отримати курси валют",
    description=(
        "Отримує курси валют з зовнішнього REST API. Результат кешується "
        "на налаштований проміжок часу."
    ),
)
async def get_exchange_rates(
    base: str = Path(pattern=r"^[A-Za-z]{3}$", description="Три літери коду валюти"),
    service: ExchangeRateService = Depends(get_exchange_rate_service),
) -> ExchangeRateResponse:
    return await service.get_rates(base)
