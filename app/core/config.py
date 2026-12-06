"""Application settings loaded from environment variables and `.env`."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_JWT_SECRET_LENGTH = 32
PLACEHOLDER_JWT_SECRETS = frozenset({"", "change-me", "changeme"})


class Settings(BaseSettings):
    """Runtime configuration. Secrets come from the environment, never from code."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "BagTrack"
    database_url: str = "postgresql+psycopg://bagtrack:bagtrack@localhost:5432/bagtrack"
    jwt_secret: str = Field(default="", repr=False, validate_default=True)
    jwt_algorithm: Literal["HS256"] = "HS256"
    jwt_expire_minutes: int = 60
    # Simulated mail (MailHog) defaults for local development.
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_from: str = "no-reply@bagtrack.local"

    @field_validator("jwt_secret")
    @classmethod
    def _validate_jwt_secret(cls, value: str) -> str:
        """Fail at startup when the signing secret is missing, weak or a placeholder."""
        if value.strip().lower() in PLACEHOLDER_JWT_SECRETS:
            raise ValueError(
                "JWT_SECRET is missing or still a placeholder; generate one with "
                '`python -c "import secrets; print(secrets.token_urlsafe(48))"`'
            )
        if len(value) < MIN_JWT_SECRET_LENGTH:
            raise ValueError(
                f"JWT_SECRET must be at least {MIN_JWT_SECRET_LENGTH} characters long"
            )
        return value


@lru_cache
def get_settings() -> Settings:
    """Return the cached settings instance."""
    return Settings()
