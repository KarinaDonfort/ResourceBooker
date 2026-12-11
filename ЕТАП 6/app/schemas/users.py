from typing import Literal

from pydantic import Field

from app.schemas.common import ORMModel


class UserCreate(ORMModel):
    email: str = Field(
        min_length=3,
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )
    full_name: str = Field(min_length=1, max_length=255)


class UserResponse(ORMModel):
    id: int
    email: str
    full_name: str
    role: str


class UserRoleUpdate(ORMModel):
    role: Literal["admin", "manager", "client"]


class UserSummary(ORMModel):
    id: int
    email: str
    full_name: str
    role: str
