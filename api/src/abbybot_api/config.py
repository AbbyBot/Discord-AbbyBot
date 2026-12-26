"""API settings: the core settings plus the Discord application and the web address."""

import re
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator

from abbybot_core.config import CoreSettings
from abbybot_core.i18n import Locale

_WEBHOOK = re.compile(r"https://(?:\w+\.)?discord(?:app)?\.com/api/webhooks/\d+/[\w-]+")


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

    # Private channel where the team is told about new errors and services that are down.
    alerts_webhook_url: SecretStr | None = None
    alerts_language: Locale = Locale.EN

    @field_validator("alerts_webhook_url")
    @classmethod
    def _require_webhook(cls, value: SecretStr | None) -> SecretStr | None:
        url = value.get_secret_value().strip() if value else ""
        if not url:
            return None
        if not _WEBHOOK.fullmatch(url):
            raise ValueError("must look like https://discord.com/api/webhooks/<id>/<token>")
        return SecretStr(url)

    @field_validator("alerts_language", mode="before")
    @classmethod
    def _blank_language_is_default(cls, value: object) -> object:
        return value.strip().lower() or Locale.EN if isinstance(value, str) else value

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
