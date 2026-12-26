"""Background job queue (Redis + arq). Services enqueue; the worker package executes.

The bot and the worker only share job *names* and arguments, so either side can scale or be
redeployed independently.
"""

from typing import Protocol

from arq import create_pool
from arq.connections import ArqRedis, RedisSettings

PROCESS_IMAGE_JOB = "process_image"


class JobQueue(Protocol):
    async def enqueue(self, job_name: str, *args: str) -> None: ...


class ArqQueue:
    def __init__(self, redis: ArqRedis) -> None:
        self._redis = redis

    @classmethod
    async def connect(cls, redis_url: str) -> "ArqQueue":
        return cls(await create_pool(RedisSettings.from_dsn(redis_url)))

    async def enqueue(self, job_name: str, *args: str) -> None:
        await self._redis.enqueue_job(job_name, *args)

    async def close(self) -> None:
        await self._redis.aclose()


class MemoryQueue:
    """Records enqueued jobs instead of running them (tests)."""

    def __init__(self) -> None:
        self.jobs: list[tuple[str, tuple[str, ...]]] = []

    async def enqueue(self, job_name: str, *args: str) -> None:
        self.jobs.append((job_name, args))
