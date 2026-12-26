"""Answers what the dashboard asks for (see ``abbybot_core.requests``)."""

import asyncio
import logging
from collections.abc import Awaitable, Callable

from redis.asyncio import Redis

from abbybot_bot.bot import SIGNALS_RETRY_DELAY, AbbyBot
from abbybot_core.requests import BotRequest, RedisRequests

log = logging.getLogger(__name__)


class RequestListener[RequestT: BotRequest]:
    """Hands every request to ``handle``, whose result is the answer (``failed`` if it raises)."""

    def __init__(
        self,
        bot: AbbyBot,
        requests: Callable[[Redis], RedisRequests[RequestT]],
        handle: Callable[[RequestT], Awaitable[str]],
    ) -> None:
        self._bot = bot
        self._requests = requests
        self._handle = handle
        self._listener: asyncio.Task[None] | None = None
        self._running: set[asyncio.Task[None]] = set()

    def start(self) -> None:
        self._listener = asyncio.create_task(self._listen())

    def stop(self) -> None:
        if self._listener is not None:
            self._listener.cancel()

    async def _listen(self) -> None:
        while True:
            try:
                await self._bot.wait_until_ready()
                async with Redis.from_url(self._bot.settings.redis_url) as redis:
                    requests = self._requests(redis)
                    async for request in requests.listen():
                        task = asyncio.create_task(self._answer(requests, request))
                        self._running.add(task)
                        task.add_done_callback(self._running.discard)
            except Exception as error:
                log.warning("Not listening for dashboard requests (%s), retrying", error)
            await asyncio.sleep(SIGNALS_RETRY_DELAY)

    async def _answer(self, requests: RedisRequests[RequestT], request: RequestT) -> None:
        try:
            result = await self._handle(request)
        except Exception:
            log.exception(
                "%s failed in guild %s",
                type(request).__name__,
                request.guild_id,
                extra={"guild_id": request.guild_id},
            )
            result = "failed"
        await requests.answer(request, result)
