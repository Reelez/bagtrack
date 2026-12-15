"""Application settings loaded from environment variables and `.env`."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_JWT_SECRET_LENGTH = 32
PLACEHOLDER_JWT_SECRETS = frozenset({"", "change-me", "changeme"})
MIN_ID_HASH_KEY_LENGTH = 32
PLACEHOLDER_ID_HASH_KEYS = PLACEHOLDER_JWT_SECRETS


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
    # Server-side key of the HMAC that protects ticket ids (ADR-0009).
    id_hash_key: str = Field(default="", repr=False, validate_default=True)
    # Public ticket lookup (ADR-0009): ticket token and abuse protection.
    ticket_token_expire_minutes: int = Field(default=30, ge=1)
    lookup_max_failures_per_ip: int = Field(default=10, ge=1)
    lookup_max_failures_per_ticket: int = Field(default=5, ge=1)
    lookup_max_failures_per_flight: int = Field(default=5, ge=1)
    lookup_window_seconds: int = Field(default=900, ge=1)
    lookup_lockout_seconds: int = Field(default=900, ge=1)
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

    @field_validator("id_hash_key")
    @classmethod
    def _validate_id_hash_key(cls, value: str) -> str:
        """Fail at startup when the ID hashing key is missing, weak or a placeholder."""
        if value.strip().lower() in PLACEHOLDER_ID_HASH_KEYS:
            raise ValueError(
                "ID_HASH_KEY is missing or still a placeholder; generate one with "
                '`python -c "import secrets; print(secrets.token_urlsafe(48))"`'
            )
        if len(value) < MIN_ID_HASH_KEY_LENGTH:
            raise ValueError(
                f"ID_HASH_KEY must be at least {MIN_ID_HASH_KEY_LENGTH} characters long"
            )
        return value

    @model_validator(mode="after")
    def _keys_must_differ(self) -> "Settings":
        """One key must not serve two purposes (token signing and ID hashing)."""
        if self.id_hash_key == self.jwt_secret:
            raise ValueError("ID_HASH_KEY must be different from JWT_SECRET")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return the cached settings instance."""
    return Settings()
