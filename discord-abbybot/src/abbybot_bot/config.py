"""Bot settings: the core settings plus what only the Discord client needs."""

from functools import lru_cache
from typing import Annotated

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import NoDecode

from abbybot_core.config import CoreSettings


class BotSettings(CoreSettings):
    discord_token: SecretStr
    # Slash commands are synced instantly to this guild while developing.
    dev_guild_id: int | None = None
    # Sync slash commands globally at startup. Off by default: global syncs are rate limited
    # and only needed when commands change (the owner `sync` command does it on demand too).
    sync_commands: bool = False
    # Public address of the dashboard, shown in /help. Empty hides it.
    web_url: str | None = None
    # Custom emojis AbbyBot sprinkles into some replies, e.g. "<:a:123>,<:b:456>".
    emojis: Annotated[list[str], NoDecode] = Field(default_factory=list)

    @field_validator("discord_token")
    @classmethod
    def _require_token(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("DISCORD_TOKEN is empty")
        return value

    @field_validator("dev_guild_id", "web_url", mode="before")
    @classmethod
    def _blank_is_none(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("emojis", mode="before")
    @classmethod
    def _split_emojis(cls, value: object) -> object:
        if isinstance(value, str):
            return [emoji.strip() for emoji in value.split(",") if emoji.strip()]
        return value


@lru_cache
def get_bot_settings() -> BotSettings:
    return BotSettings()  # type: ignore[call-arg]  # values come from the environment
