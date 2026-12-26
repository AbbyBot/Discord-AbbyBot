"""Cross-process notifications (Redis pub/sub): "this guild's (or user's) settings changed".

The API publishes after saving; the bot listens and drops its cached copy, so changes made in the
dashboard apply immediately. Delivery is best effort: a missed signal only means the bot notices
the change when its cache entry expires.
"""

import logging
from collections.abc import AsyncIterator
from typing import Literal, Protocol

from redis.asyncio import Redis

log = logging.getLogger(__name__)

CHANGES_CHANNEL = "abbybot:guild-settings"

type Changed = tuple[Literal["guild", "user"], int]


class Signals(Protocol):
    async def guild_changed(self, guild_id: int) -> None: ...

    async def user_changed(self, user_id: int) -> None: ...


class RedisSignals:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def guild_changed(self, guild_id: int) -> None:
        await self._announce("guild", guild_id)

    async def user_changed(self, user_id: int) -> None:
        await self._announce("user", user_id)

    async def _announce(self, what: str, id_: int) -> None:
        try:
            await self._redis.publish(CHANGES_CHANNEL, f"{what}:{id_}")
        except Exception:
            log.exception("Could not announce the change of %s %s", what, id_)

    async def listen(self) -> AsyncIterator[Changed | None]:
        """Yield ``None`` once subscribed, then everything that changes."""
        async with self._redis.pubsub() as pubsub:
            await pubsub.subscribe(CHANGES_CHANNEL)
            yield None
            async for message in pubsub.listen():
                if message["type"] != "message":
                    continue
                what, _, id_ = message["data"].decode().partition(":")
                if what in ("guild", "user") and id_.isdecimal():
                    yield what, int(id_)
                else:
                    log.warning("Ignoring malformed signal: %r", message["data"])
