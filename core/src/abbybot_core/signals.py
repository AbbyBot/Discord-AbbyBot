"""Cross-process notifications (Redis pub/sub): "the settings of this guild changed".

The API publishes after saving; the bot listens and drops its cached copy, so changes made in the
dashboard apply immediately. Delivery is best effort: a missed signal only means the bot notices
the change when its cache entry expires.
"""

import logging
from collections.abc import AsyncIterator
from typing import Protocol

from redis.asyncio import Redis

log = logging.getLogger(__name__)

GUILD_SETTINGS_CHANNEL = "abbybot:guild-settings"


class GuildSignals(Protocol):
    async def guild_changed(self, guild_id: int) -> None: ...


class RedisGuildSignals:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def guild_changed(self, guild_id: int) -> None:
        try:
            await self._redis.publish(GUILD_SETTINGS_CHANNEL, str(guild_id))
        except Exception:
            log.exception("Could not announce the settings change of guild %s", guild_id)

    async def listen(self) -> AsyncIterator[int | None]:
        """Yield ``None`` once subscribed, then the ID of every guild that changes."""
        async with self._redis.pubsub() as pubsub:
            await pubsub.subscribe(GUILD_SETTINGS_CHANNEL)
            yield None
            async for message in pubsub.listen():
                if message["type"] != "message":
                    continue
                try:
                    yield int(message["data"])
                except ValueError:
                    log.warning("Ignoring malformed guild signal: %r", message["data"])
