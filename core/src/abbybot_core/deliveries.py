"""Whether AbbyBot's own messages and roles arrive, so the dashboard can say when they do not.

The bot writes and the API reads, through Redis. Best effort: nothing fails because of it.
"""

import json
import logging
import time
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

from redis.asyncio import Redis

log = logging.getLogger(__name__)

KEEP = 7 * 24 * 3600  # seconds


class Delivery(StrEnum):
    SENT = "sent"
    CHANNEL_MISSING = "channel_missing"  # deleted, or not a place for messages
    FORBIDDEN = "forbidden"
    ROLES_FORBIDDEN = "roles_forbidden"
    FAILED = "failed"  # Discord had a problem


@dataclass(frozen=True, slots=True)
class DeliveryProblem:
    module: str  # a field of GuildConfig
    reason: Delivery
    at: float  # Unix time of the last failure


class Deliveries(Protocol):
    async def record(self, guild_id: int, module: str, result: Delivery) -> None: ...

    async def problems(self, guild_id: int) -> list[DeliveryProblem]: ...

    async def clear(self, guild_id: int, modules: Iterable[str]) -> None: ...


class RedisDeliveries:
    def __init__(self, redis: Redis) -> None:
        self._redis: Any = redis  # its hash commands are typed as sync or async at once
        # Modules known to work, so that normal traffic does not write anything.
        self._working: set[tuple[int, str]] = set()

    @staticmethod
    def _key(guild_id: int) -> str:
        return f"abbybot:delivery-problems:{guild_id}"

    async def record(self, guild_id: int, module: str, result: Delivery) -> None:
        source = (guild_id, module)
        if result is Delivery.SENT and source in self._working:
            return
        key = self._key(guild_id)
        try:
            if result is Delivery.SENT:
                await self._redis.hdel(key, module)
                self._working.add(source)
            else:
                self._working.discard(source)
                value = json.dumps({"reason": result.value, "at": time.time()})
                await self._redis.hset(key, module, value)
                await self._redis.expire(key, KEEP)
        except Exception as error:
            log.warning("Could not record a delivery result: %r", error)

    async def problems(self, guild_id: int) -> list[DeliveryProblem]:
        try:
            stored = await self._redis.hgetall(self._key(guild_id))
            return [
                DeliveryProblem(_text(module), Delivery(value["reason"]), value["at"])
                for module, raw in stored.items()
                if (value := json.loads(raw))
            ]
        except Exception as error:
            log.warning("Could not read the delivery problems: %r", error)
            return []

    async def clear(self, guild_id: int, modules: Iterable[str]) -> None:
        names = list(modules)
        if not names:
            return
        try:
            await self._redis.hdel(self._key(guild_id), *names)
        except Exception as error:
            log.warning("Could not clear the delivery problems: %r", error)


def _text(value: bytes | str) -> str:
    return value.decode() if isinstance(value, bytes) else value
