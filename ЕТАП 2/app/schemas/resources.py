from datetime import datetime
from decimal import Decimal

from pydantic import Field

from app.schemas.common import ORMModel
from app.schemas.relationships import BookingSummary
from app.schemas.users import UserSummary


class ResourceCreate(ORMModel):
    owner_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=255)
    resource_type: str = Field(min_length=1, max_length=100)
    description: str | None = None
    hourly_price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    is_active: bool = True


class ResourceUpdate(ORMModel):
    owner_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=255)
    resource_type: str = Field(min_length=1, max_length=100)
    description: str | None
    hourly_price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    is_active: bool


class ResourceResponse(ORMModel):
    id: int
    owner_id: int
    name: str
    resource_type: str
    description: str | None
    hourly_price: Decimal
    is_active: bool
    created_at: datetime
    owner: UserSummary
    bookings: list["BookingSummary"]
