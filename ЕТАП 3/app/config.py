from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ResourceBooker"
    database_url: str = "sqlite:///./resourcebooker.db"
    upload_dir: Path = Path("./uploads")
    max_upload_size_bytes: int = Field(default=5 * 1024 * 1024, gt=0)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
