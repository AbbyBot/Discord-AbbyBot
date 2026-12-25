"""API settings: the core settings plus the Discord application and the web address."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator

from abbybot_core.config import CoreSettings


class ApiSettings(CoreSettings):
    # The bot token reads channels and roles; the client credentials log users in.
    discord_token: SecretStr
    discord_client_id: str
    discord_client_secret: SecretStr

    # Where users open the dashboard. The API is served under the same origin, at /api.
    web_url: str = "http://localhost:5173"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    # Folder with the built dashboard. Empty while developing: Vite serves it.
    web_dist_dir: Path | None = None

    discord_api_url: str = "https://discord.com/api/v10"
    discord_authorize_url: str = "https://discord.com/oauth2/authorize"

    @field_validator("discord_token", "discord_client_secret")
    @classmethod
    def _require_secret(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("must not be empty")
        return value

    @field_validator("discord_client_id")
    @classmethod
    def _require_client_id(cls, value: str) -> str:
        if not value.strip().isdigit():
            raise ValueError("DISCORD_CLIENT_ID must be the application's numeric ID")
        return value.strip()

    @field_validator("web_url", mode="before")
    @classmethod
    def _clean_web_url(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().rstrip("/") or "http://localhost:5173"
        return value

    @field_validator("web_dist_dir", mode="before")
    @classmethod
    def _blank_is_none(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @property
    def redirect_uri(self) -> str:
        return f"{self.web_url}/api/auth/callback"

    @property
    def secure_cookies(self) -> bool:
        return self.web_url.startswith("https://")


@lru_cache
def get_api_settings() -> ApiSettings:
    return ApiSettings()  # type: ignore[call-arg]  # values come from the environment
