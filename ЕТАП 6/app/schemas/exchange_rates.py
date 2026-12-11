from datetime import datetime

from pydantic import BaseModel


class ExchangeRateResponse(BaseModel):
    base: str
    rates: dict[str, float]
    source_updated_at: str | None
    fetched_at: datetime
