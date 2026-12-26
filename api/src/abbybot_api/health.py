"""Is everything AbbyBot depends on working? For the internal panel."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Protocol

from arq.constants import default_queue_name, health_check_key_suffix
from redis.asyncio import Redis
from sqlalchemy import text

from abbybot_core.config import CoreSettings
from abbybot_core.db import Database
from abbybot_core.storage import S3Storage

log = logging.getLogger(__name__)

TIMEOUT = 4.0  # seconds
WORKER_KEY = default_queue_name + health_check_key_suffix


class Health(Protocol):
    async def check(self) -> dict[str, bool]: ...


class LiveHealth:
    def __init__(self, settings: CoreSettings, database: Database, redis: Redis) -> None:
        self._settings = settings
        self._database = database
        self._redis = redis

    async def check(self) -> dict[str, bool]:
        checks: dict[str, Callable[[], Awaitable[bool]]] = {
            "worker": self._worker,
            "database": self._database_answers,
            "redis": self._redis_answers,
            "storage": self._storage_answers,
        }
        results = await asyncio.gather(*(self._try(name, run) for name, run in checks.items()))
        return dict(zip(checks, results, strict=True))

    @staticmethod
    async def _try(name: str, run: Callable[[], Awaitable[bool]]) -> bool:
        try:
            async with asyncio.timeout(TIMEOUT):
                return await run()
        except Exception as error:
            log.warning("Health check failed for %s: %r", name, error)
            return False

    async def _worker(self) -> bool:
        """The worker renews this key every minute."""
        return bool(await self._redis.exists(WORKER_KEY))

    async def _database_answers(self) -> bool:
        async with self._database.engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        return True

    async def _redis_answers(self) -> bool:
        await self._redis.set("abbybot:health", 1, ex=60)  # a full Redis reads but cannot write
        return True

    async def _storage_answers(self) -> bool:
        async with S3Storage.from_settings(self._settings) as storage:
            await storage.ping()
        return True
