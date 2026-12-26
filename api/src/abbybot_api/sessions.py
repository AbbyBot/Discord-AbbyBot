"""Server-side sessions: the browser only holds a random ID; everything else is in Redis."""

import json
import secrets
from dataclasses import asdict, dataclass
from typing import Protocol

from redis.asyncio import Redis

MAX_SESSION_SECONDS = 7 * 24 * 3600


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
        await self._redis.delete(self._key(session_id))
