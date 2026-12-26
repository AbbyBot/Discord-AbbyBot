"""Questions the dashboard asks the running bot, through Redis.

The API publishes a request and waits for its answer. Nobody listening means the bot is off.
"""

import asyncio
import logging
import uuid
from collections.abc import AsyncIterator
from typing import ClassVar

from pydantic import BaseModel, Field, ValidationError
from redis.asyncio import Redis

log = logging.getLogger(__name__)

ANSWER_TIMEOUT = 8  # seconds


class BotOfflineError(Exception):
    """Nobody answered: the bot is not running or not connected to Redis."""


class BotRequest(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    guild_id: int
    user_id: int  # who asked


class RedisRequests[RequestT: BotRequest]:
    """Both ends of one kind of request. Subclasses say which one."""

    CHANNEL: ClassVar[str]

    def __init__(self, redis: Redis, model: type[RequestT]) -> None:
        self._redis = redis
        self._model = model

    def _answer_key(self, request: BotRequest) -> str:
        return f"{self.CHANNEL}:{request.id}"

    async def ask(self, request: RequestT) -> str:
        """Send a request and wait for its answer. Raises :class:`BotOfflineError`."""
        if not await self._redis.publish(self.CHANNEL, request.model_dump_json()):
            raise BotOfflineError
        # Polling, because a blocking read would be cut by clients with a socket timeout.
        for _ in range(ANSWER_TIMEOUT * 10):
            answer = await self._redis.getdel(self._answer_key(request))
            if answer is not None:
                return answer.decode() if isinstance(answer, bytes) else str(answer)
            await asyncio.sleep(0.1)
        raise BotOfflineError

    async def listen(self) -> AsyncIterator[RequestT]:
        async with self._redis.pubsub() as pubsub:
            await pubsub.subscribe(self.CHANNEL)
            async for message in pubsub.listen():
                if message["type"] != "message":
                    continue
                try:
                    yield self._model.model_validate_json(message["data"])
                except ValidationError:
                    log.warning("Ignoring a malformed request on %s", self.CHANNEL)

    async def answer(self, request: RequestT, result: str) -> None:
        await self._redis.set(self._answer_key(request), result, ex=30)
