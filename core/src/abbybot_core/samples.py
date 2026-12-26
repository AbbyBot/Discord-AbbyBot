"""Test messages: the dashboard asks and the bot sends them, exactly like the real ones."""

from enum import StrEnum
from typing import Any, Protocol

from pydantic import BaseModel
from redis.asyncio import Redis

from abbybot_core.deliveries import Delivery
from abbybot_core.i18n import Locale
from abbybot_core.requests import BotRequest, RedisRequests


class SampleKind(StrEnum):
    WELCOME = "welcome"
    WELCOME_DM = "welcome_dm"
    GOODBYE = "goodbye"
    BIRTHDAY = "birthday"
    LOG_MODERATION = "log_moderation"
    LOG_MEMBERS = "log_members"
    LOG_MESSAGES = "log_messages"
    LOG_SERVER = "log_server"
    LOG_VOICE = "log_voice"

    @property
    def module(self) -> str:
        """The field of GuildConfig it belongs to."""
        return "welcome" if self is SampleKind.WELCOME_DM else self.value


class SampleRequest(BotRequest):
    """The message is written as if it were about whoever asked."""

    kind: SampleKind
    locale: Locale
    config: dict[str, Any]  # the module as it is in the editor, maybe not saved yet


class SampleSender(Protocol):
    async def send(
        self, guild_id: int, user_id: int, kind: SampleKind, locale: Locale, config: BaseModel
    ) -> Delivery: ...


class RedisSamples(RedisRequests[SampleRequest]):
    CHANNEL = "abbybot:samples"

    def __init__(self, redis: Redis) -> None:
        super().__init__(redis, SampleRequest)

    async def send(
        self, guild_id: int, user_id: int, kind: SampleKind, locale: Locale, config: BaseModel
    ) -> Delivery:
        request = SampleRequest(
            guild_id=guild_id,
            user_id=user_id,
            kind=kind,
            locale=locale,
            config=config.model_dump(mode="json"),
        )
        return Delivery(await self.ask(request))
