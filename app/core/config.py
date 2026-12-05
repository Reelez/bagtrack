"""Application settings loaded from environment variables and `.env`."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration. Secrets come from the environment, never from code."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "BagTrack"
    database_url: str = "postgresql+psycopg://bagtrack:bagtrack@localhost:5432/bagtrack"
    jwt_secret: str = Field(default="", repr=False)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    # Simulated mail (MailHog) defaults for local development.
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_from: str = "no-reply@bagtrack.local"


@lru_cache
def get_settings() -> Settings:
    """Return the cached settings instance."""
    return Settings()
