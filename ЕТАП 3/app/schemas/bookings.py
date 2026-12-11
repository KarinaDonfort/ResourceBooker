from datetime import datetime
from typing import Literal

from pydantic import Field, model_validator

from app.schemas.common import ORMModel
from app.schemas.relationships import ResourceSummary
from app.schemas.users import UserSummary

BookingStatus = Literal["pending", "confirmed", "cancelled", "completed"]


class BookingCreate(ORMModel):
    resource_id: int = Field(gt=0)
    client_id: int = Field(gt=0)
    start_at: datetime
    end_at: datetime
    status: BookingStatus = "pending"

    @model_validator(mode="after")
    def validate_period(self) -> "BookingCreate":
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be later than start_at")
        return self


class BookingUpdate(ORMModel):
    resource_id: int = Field(gt=0)
    client_id: int = Field(gt=0)
    start_at: datetime
    end_at: datetime
    status: BookingStatus

    @model_validator(mode="after")
    def validate_period(self) -> "BookingUpdate":
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be later than start_at")
        return self


class BookingResponse(ORMModel):
    id: int
    resource_id: int
    client_id: int
    start_at: datetime
    end_at: datetime
    status: str
    created_at: datetime
    resource: ResourceSummary
    client: UserSummary
