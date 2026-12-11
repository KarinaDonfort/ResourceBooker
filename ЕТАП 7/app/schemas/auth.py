from pydantic import Field, SecretStr

from app.schemas.common import ORMModel


class RegisterRequest(ORMModel):
    email: str = Field(
        min_length=3,
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )
    full_name: str = Field(min_length=1, max_length=255)
    password: SecretStr = Field(min_length=12, max_length=128)


class LoginRequest(ORMModel):
    email: str = Field(
        min_length=3,
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )
    password: SecretStr = Field(min_length=1, max_length=128)


class RefreshRequest(ORMModel):
    refresh_token: str = Field(min_length=1, max_length=4096)


class TokenPair(ORMModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class OAuthAuthorizationResponse(ORMModel):
    authorization_url: str
