from typing import Literal
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ResourceBooker"
    database_url: str = "sqlite:///./resourcebooker.db"
    upload_dir: Path = Path("./uploads")
    max_upload_size_bytes: int = Field(default=5 * 1024 * 1024, gt=0)
    app_env: Literal["development", "production"] = "development"
    exchange_rate_api_url: str = "https://open.er-api.com/v6/latest"
    external_api_timeout_seconds: float = Field(default=3.0, gt=0, le=60)
    exchange_rate_cache_ttl_seconds: int = Field(default=300, ge=0, le=86400)
    notification_processing_delay_seconds: float = Field(default=0.1, ge=0, le=60)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
