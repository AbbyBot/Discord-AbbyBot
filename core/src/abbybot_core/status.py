"""Whether the bot is connected to Discord, announced through Redis for the dashboard.

The announcement expires by itself, so a bot that crashed stops looking connected.
"""

import json
import logging
from dataclasses import asdict, dataclass
from typing import Protocol

from redis.asyncio import Redis

log = logging.getLogger(__name__)

BEAT_INTERVAL = 20  # seconds
EXPIRES_AFTER = 70  # seconds: three missed beats


@dataclass(frozen=True, slots=True)
class BotStatus:
    latency_ms: int | None


class StatusBoard(Protocol):
    async def announce(self, status: BotStatus) -> None: ...

    async def withdraw(self) -> None: ...

    async def read(self) -> BotStatus | None:
        """``None`` when the bot is not connected."""
        ...


class RedisStatusBoard:
    KEY = "abbybot:bot-status"

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def announce(self, status: BotStatus) -> None:
        try:
            await self._redis.set(self.KEY, json.dumps(asdict(status)), ex=EXPIRES_AFTER)
        except Exception as error:
            log.debug("Could not announce the bot status: %r", error)

    async def withdraw(self) -> None:
        try:
            await self._redis.delete(self.KEY)
        except Exception as error:
            log.debug("Could not withdraw the bot status: %r", error)

    async def read(self) -> BotStatus | None:
        raw = await self._redis.get(self.KEY)
        return None if raw is None else BotStatus(**json.loads(raw))
