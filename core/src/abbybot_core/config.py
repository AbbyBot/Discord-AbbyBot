"""Application settings, read from the environment (and ``.env``) once and validated."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class CoreSettings(BaseSettings):
    """Settings shared by every AbbyBot application (bot, worker, API).

    Applications that need more settings subclass this one, e.g. the bot adds the Discord token.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(description="SQLAlchemy URL, e.g. postgresql+asyncpg://...")
    database_echo: bool = False
    redis_url: str = "redis://localhost:6379/0"
    log_level: LogLevel = "INFO"

    # S3-compatible object storage (SeaweedFS locally, S3/R2/MinIO in production).
    s3_endpoint_url: str | None = "http://localhost:9000"
    s3_access_key: SecretStr = SecretStr("abbybot")
    s3_secret_key: SecretStr = SecretStr("abbybot-secret")
    s3_bucket: str = "abbybot"
    s3_region: str = "us-east-1"

    @field_validator("database_url")
    @classmethod
    def _require_async_postgres(cls, value: str) -> str:
        if not value.startswith("postgresql+asyncpg://"):
            raise ValueError("DATABASE_URL must use the async driver: postgresql+asyncpg://...")
        return value

    @field_validator("s3_endpoint_url", mode="before")
    @classmethod
    def _blank_endpoint_is_none(cls, value: object) -> object:
        # Empty means "use AWS S3 itself".
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("log_level", mode="before")
    @classmethod
    def _upper_log_level(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value


@lru_cache
def get_core_settings() -> CoreSettings:
    """Return the process-wide core settings (loaded on first use)."""
    return CoreSettings()  # type: ignore[call-arg]  # values come from the environment
