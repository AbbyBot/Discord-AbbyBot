"""Server-side sessions: the browser only holds a random ID; everything else is in Redis."""

import json
import secrets
from dataclasses import asdict, dataclass
from typing import Any, Protocol

from redis.asyncio import Redis

MAX_SESSION_SECONDS = 7 * 24 * 3600
GUILDS_TTL = 60  # how long a user keeps access after losing their permissions
PROFILE_TTL = 300  # how long a new avatar or decoration takes to show up


@dataclass(frozen=True, slots=True)
class Session:
    user_id: str
    username: str
    avatar: str | None
    access_token: str


class SessionStore(Protocol):
    async def create(self, session: Session, ttl: int) -> str: ...

    async def get(self, session_id: str) -> Session | None: ...

    async def delete(self, session_id: str) -> None: ...

    async def get_guilds(self, session_id: str) -> list[dict[str, Any]] | None: ...

    async def set_guilds(self, session_id: str, guilds: list[dict[str, Any]]) -> None: ...

    async def get_profile(self, session_id: str) -> dict[str, Any] | None: ...

    async def set_profile(self, session_id: str, profile: dict[str, Any]) -> None: ...


class RedisSessionStore:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    @staticmethod
    def _key(session_id: str) -> str:
        return f"abbybot:session:{session_id}"

    async def create(self, session: Session, ttl: int) -> str:
        session_id = secrets.token_urlsafe(32)
        await self._redis.set(self._key(session_id), json.dumps(asdict(session)), ex=ttl)
        return session_id

    async def get(self, session_id: str) -> Session | None:
        raw = await self._redis.get(self._key(session_id))
        return None if raw is None else Session(**json.loads(raw))

    async def delete(self, session_id: str) -> None:
        key = self._key(session_id)
        await self._redis.delete(key, f"{key}:guilds", f"{key}:profile")

    async def get_guilds(self, session_id: str) -> list[dict[str, Any]] | None:
        raw = await self._redis.get(f"{self._key(session_id)}:guilds")
        return None if raw is None else json.loads(raw)

    async def set_guilds(self, session_id: str, guilds: list[dict[str, Any]]) -> None:
        await self._redis.set(f"{self._key(session_id)}:guilds", json.dumps(guilds), ex=GUILDS_TTL)

    async def get_profile(self, session_id: str) -> dict[str, Any] | None:
        raw = await self._redis.get(f"{self._key(session_id)}:profile")
        return None if raw is None else json.loads(raw)

    async def set_profile(self, session_id: str, profile: dict[str, Any]) -> None:
        await self._redis.set(
            f"{self._key(session_id)}:profile", json.dumps(profile), ex=PROFILE_TTL
        )
