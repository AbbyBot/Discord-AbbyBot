"""When the worker last cleaned up, and what it deleted. For the internal panel."""

import json
import logging
import time
from dataclasses import asdict, dataclass
from typing import Protocol

from redis.asyncio import Redis

from abbybot_core.services.maintenance import CleanupReport

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class LastCleanup:
    at: float  # Unix time
    report: CleanupReport


class Chores(Protocol):
    async def record_cleanup(self, report: CleanupReport) -> None: ...

    async def last_cleanup(self) -> LastCleanup | None: ...


class RedisChores:
    KEY = "abbybot:last-clean-up"

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def record_cleanup(self, report: CleanupReport) -> None:
        try:
            await self._redis.set(self.KEY, json.dumps({"at": time.time(), **asdict(report)}))
        except Exception as error:  # the clean-up itself went well
            log.warning("Could not record the clean-up: %r", error)

    async def last_cleanup(self) -> LastCleanup | None:
        raw = await self._redis.get(self.KEY)
        if raw is None:
            return None
        saved = json.loads(raw)
        return LastCleanup(saved.pop("at"), CleanupReport(**saved))
