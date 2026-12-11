from typing import Literal
from pathlib import Path

from pydantic import Field
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ResourceBooker"
    database_url: str = "sqlite:///./resourcebooker.db"
    upload_dir: Path = Path("./uploads")
    max_upload_size_bytes: int = Field(default=5 * 1024 * 1024, gt=0)
    max_request_body_bytes: int = Field(default=6 * 1024 * 1024, gt=0)
    app_env: Literal["development", "production"] = "development"
    exchange_rate_api_url: str = "https://open.er-api.com/v6/latest"
    external_api_timeout_seconds: float = Field(default=3.0, gt=0, le=60)
    exchange_rate_cache_ttl_seconds: int = Field(default=300, ge=0, le=86400)
    notification_processing_delay_seconds: float = Field(default=0.1, ge=0, le=60)
    jwt_secret_key: str = "development-only-secret-change-before-deploying"
    jwt_access_token_minutes: int = Field(default=15, gt=0, le=1440)
    jwt_refresh_token_days: int = Field(default=7, gt=0, le=90)
    cors_allowed_origins: list[str] = Field(default_factory=list)
    enable_hsts: bool = False
    google_oauth_client_id: str | None = None
    google_oauth_client_secret: str | None = None
    google_oauth_redirect_uri: str | None = None

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.app_env == "production" and (
            self.jwt_secret_key == "development-only-secret-change-before-deploying"
            or len(self.jwt_secret_key) < 32
        ):
            raise ValueError(
                "Production requires a JWT_SECRET_KEY with at least 32 characters"
            )
        return self


settings = Settings()
