"""The second lock of the internal panel: which sessions gave the password, and failed attempts."""

import hmac
from typing import Protocol

from redis.asyncio import Redis

OPEN_FOR = 2 * 3600  # seconds; then the password is asked again
ATTEMPTS = 5
ATTEMPTS_WINDOW = 15 * 60  # seconds


class Gate(Protocol):
    async def open(self, session_id: str, stamp: str) -> None: ...

    async def is_open(self, session_id: str, stamp: str) -> bool:
        """``stamp`` changes with the password, which closes what the old one opened."""
        ...

    async def close(self, session_id: str) -> None: ...

    async def attempt(self, user_id: str) -> int:
        """Count one try. 0 = go ahead; otherwise, seconds until the next one is allowed."""
        ...

    async def forgive(self, user_id: str) -> None:
        """Forget the failed attempts, after a right password."""
        ...


class RedisGate:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    @staticmethod
    def _open_key(session_id: str) -> str:
        return f"abbybot:admin-open:{session_id}"

    @staticmethod
    def _attempts_key(user_id: str) -> str:
        return f"abbybot:admin-attempts:{user_id}"

    async def open(self, session_id: str, stamp: str) -> None:
        await self._redis.set(self._open_key(session_id), stamp, ex=OPEN_FOR)

    async def is_open(self, session_id: str, stamp: str) -> bool:
        raw = await self._redis.get(self._open_key(session_id))
        return raw is not None and hmac.compare_digest(raw, stamp.encode())

    async def close(self, session_id: str) -> None:
        await self._redis.delete(self._open_key(session_id))

    async def attempt(self, user_id: str) -> int:
        # Counted before checking the password, so trying many at once does not help.
        key = self._attempts_key(user_id)
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.set(key, 0, ex=ATTEMPTS_WINDOW, nx=True)
            pipe.incr(key)
            pipe.ttl(key)
            _, count, left = await pipe.execute()
        return 0 if count <= ATTEMPTS else max(1, int(left))

    async def forgive(self, user_id: str) -> None:
        await self._redis.delete(self._attempts_key(user_id))
