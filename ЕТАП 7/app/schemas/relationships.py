from datetime import datetime
from decimal import Decimal

from app.schemas.common import ORMModel
from app.schemas.users import UserSummary


class ResourceSummary(ORMModel):
    id: int
    name: str
    resource_type: str
    hourly_price: Decimal


class BookingSummary(ORMModel):
    id: int
    start_at: datetime
    end_at: datetime
    status: str
    client: UserSummary
