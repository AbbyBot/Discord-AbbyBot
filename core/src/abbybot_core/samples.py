"""Test messages: the dashboard asks and the bot sends them, exactly like the real ones.

Request and answer travel through Redis, which also tells whether the bot is running at all.
"""

import asyncio
import logging
import uuid
from collections.abc import AsyncIterator
from enum import StrEnum
from typing import Any, Protocol

from pydantic import BaseModel, ValidationError
from redis.asyncio import Redis

from abbybot_core.deliveries import Delivery
from abbybot_core.i18n import Locale

log = logging.getLogger(__name__)

SAMPLES_CHANNEL = "abbybot:samples"
ANSWER_TIMEOUT = 8  # seconds


class SampleKind(StrEnum):
    WELCOME = "welcome"
    WELCOME_DM = "welcome_dm"
    GOODBYE = "goodbye"
    LOG_MODERATION = "log_moderation"
    LOG_MEMBERS = "log_members"
    LOG_MESSAGES = "log_messages"
    LOG_SERVER = "log_server"
    LOG_VOICE = "log_voice"

    @property
    def module(self) -> str:
        """The field of GuildConfig it belongs to."""
        return "welcome" if self is SampleKind.WELCOME_DM else self.value


class SampleRequest(BaseModel):
    id: str
    guild_id: int
    user_id: int  # who asked: the message is written as if it were about them
    kind: SampleKind
    locale: Locale
    config: dict[str, Any]  # the module as it is in the editor, maybe not saved yet


class BotOfflineError(Exception):
    """Nobody answered: the bot is not running or not connected to Redis."""


class SampleSender(Protocol):
    async def send(
        self, guild_id: int, user_id: int, kind: SampleKind, locale: Locale, config: BaseModel
    ) -> Delivery: ...


class RedisSamples:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    @staticmethod
    def _answer_key(request_id: str) -> str:
        return f"abbybot:sample:{request_id}"

    async def send(
        self, guild_id: int, user_id: int, kind: SampleKind, locale: Locale, config: BaseModel
    ) -> Delivery:
        """Ask the bot and wait for the result. Raises :class:`BotOfflineError`."""
        request = SampleRequest(
            id=uuid.uuid4().hex,
            guild_id=guild_id,
            user_id=user_id,
            kind=kind,
            locale=locale,
            config=config.model_dump(mode="json"),
        )
        if not await self._redis.publish(SAMPLES_CHANNEL, request.model_dump_json()):
            raise BotOfflineError
        key = self._answer_key(request.id)
        # Polling, because a blocking read would be cut by clients with a socket timeout.
        for _ in range(ANSWER_TIMEOUT * 10):
            answer = await self._redis.getdel(key)
            if answer is not None:
                return Delivery(answer.decode() if isinstance(answer, bytes) else answer)
            await asyncio.sleep(0.1)
        raise BotOfflineError

    async def listen(self) -> AsyncIterator[SampleRequest]:
        async with self._redis.pubsub() as pubsub:
            await pubsub.subscribe(SAMPLES_CHANNEL)
            async for message in pubsub.listen():
                if message["type"] != "message":
                    continue
                try:
                    yield SampleRequest.model_validate_json(message["data"])
                except ValidationError:
                    log.warning("Ignoring a malformed test request")

    async def answer(self, request: SampleRequest, result: Delivery) -> None:
        await self._redis.set(self._answer_key(request.id), result.value, ex=30)
