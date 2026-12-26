"""Copies of Discord's data in Redis, so the dashboard rarely has to ask Discord."""

import asyncio
import json
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol
from weakref import WeakValueDictionary

from redis.asyncio import Redis


class SnapshotStore(Protocol):
    async def get(self, key: str) -> Any | None: ...

    async def set(self, key: str, value: Any, ttl: int) -> None: ...

    async def delete(self, *keys: str) -> None: ...

    async def claim(self, key: str, seconds: int) -> int:
        """Take ``key`` for some seconds. 0 = taken now; otherwise, seconds until it is free."""
        ...


class RedisSnapshotStore:
    PREFIX = "abbybot:dashboard:"

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def get(self, key: str) -> Any | None:
        raw = await self._redis.get(self.PREFIX + key)
        return None if raw is None else json.loads(raw)

    async def set(self, key: str, value: Any, ttl: int) -> None:
        await self._redis.set(self.PREFIX + key, json.dumps(value), ex=ttl)

    async def delete(self, *keys: str) -> None:
        await self._redis.delete(*(self.PREFIX + key for key in keys))

    async def claim(self, key: str, seconds: int) -> int:
        if await self._redis.set(self.PREFIX + key, 1, ex=seconds, nx=True):
            return 0
        return max(1, int(await self._redis.ttl(self.PREFIX + key)))


@dataclass(frozen=True, slots=True)
class Lifetime:
    fresh: int  # seconds during which the copy is used without asking again
    keep: int  # seconds it stays as a fallback for when asking again fails


class Snapshots:
    # A refresh accepts copies this recent, so simultaneous refreshes ask only once.
    JUST_NOW = 3

    def __init__(self, store: SnapshotStore) -> None:
        self.store = store
        self._locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()

    async def get(
        self,
        key: str,
        load: Callable[[], Awaitable[Any]],
        lifetime: Lifetime,
        *,
        fallback_on: type[Exception],
        never_on: tuple[type[Exception], ...] = (),
        refresh: bool = False,
    ) -> Any:
        """The stored copy while it is fresh; otherwise whatever ``load`` returns.

        If ``load`` raises ``fallback_on`` an older copy is used, except after ``never_on`` (the
        copy is no longer valid) or when a ``refresh`` was asked for.
        """
        max_age = self.JUST_NOW if refresh else lifetime.fresh
        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:  # simultaneous requests share one answer
            copy = await self.store.get(key)
            if copy is not None and time.time() - copy["at"] < max_age:
                return copy["data"]
            try:
                data = await load()
            except never_on:
                await self.store.delete(key)
                raise
            except fallback_on:
                if copy is None or refresh:
                    raise
                return copy["data"]
            await self.store.set(key, {"at": time.time(), "data": data}, lifetime.keep)
            return data
