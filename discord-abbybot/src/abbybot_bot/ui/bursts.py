"""Keeps AbbyBot within Discord's limits when many things happen at once (raids, mass bans)."""

import asyncio
import time
from collections import deque
from collections.abc import Awaitable, Callable, Hashable
from dataclasses import dataclass, field

import discord

from abbybot_bot.ui.channels import GuildMessageable, send_safely
from abbybot_core.deliveries import Delivery
from abbybot_core.i18n import Locale, t

MAX_EMBEDS = 10  # per message, set by Discord
MAX_CHARACTERS = 6000  # of all the embeds of a message, set by Discord
CLOSING_TIME = 5.0  # seconds to send what is left when the bot stops

# Receives where the embeds came from (as given to ``send``) and what happened to them.
type Report = Callable[[Hashable, Delivery], Awaitable[None]]


@dataclass(slots=True)
class _Queue:
    channel: GuildMessageable
    locale: Locale
    embeds: deque[tuple[Hashable, discord.Embed]] = field(default_factory=deque)
    omitted: int = 0


class EmbedOutbox:
    """Sends the first embed right away and groups the ones that follow it closely."""

    INTERVAL = 2.0  # seconds between messages to the same channel
    MAX_WAITING = 300  # per channel; beyond this they are only counted

    def __init__(self, report: Report) -> None:
        self._report = report
        self._queues: dict[int, _Queue] = {}
        self._tasks: dict[int, asyncio.Task[None]] = {}

    async def send(
        self, channel: GuildMessageable, embed: discord.Embed, locale: Locale, source: Hashable
    ) -> None:
        queue = self._queues.get(channel.id)
        if queue is None:
            self._queues[channel.id] = _Queue(channel, locale)
            self._tasks[channel.id] = asyncio.create_task(self._drain(channel.id))
            await self._post(channel, [(source, embed)])
        elif len(queue.embeds) < self.MAX_WAITING:
            queue.embeds.append((source, embed))
        else:
            queue.omitted += 1

    async def flush(self) -> None:
        """Send everything that is waiting, without pauses."""
        for task in self._tasks.values():
            task.cancel()
        self._tasks.clear()
        queues = list(self._queues.values())
        self._queues.clear()
        for queue in queues:
            while queue.embeds or queue.omitted:
                await self._send_next(queue)

    async def close(self) -> None:
        try:
            async with asyncio.timeout(CLOSING_TIME):
                await self.flush()
        except TimeoutError:
            pass

    async def _drain(self, channel_id: int) -> None:
        queue = self._queues[channel_id]
        while True:
            await asyncio.sleep(self.INTERVAL)
            if not queue.embeds and not queue.omitted:
                del self._queues[channel_id], self._tasks[channel_id]
                return
            await self._send_next(queue)

    async def _send_next(self, queue: _Queue) -> None:
        batch: list[tuple[Hashable, discord.Embed]] = []
        size = 0
        while queue.embeds and len(batch) < MAX_EMBEDS:
            size += len(queue.embeds[0][1])
            if batch and size > MAX_CHARACTERS:
                break
            batch.append(queue.embeds.popleft())
        note = None
        if queue.omitted and not queue.embeds:
            note = t("logs.omitted", queue.locale, count=queue.omitted)
            queue.omitted = 0
        await self._post(queue.channel, batch, note)

    async def _post(
        self,
        channel: GuildMessageable,
        batch: list[tuple[Hashable, discord.Embed]],
        content: str | None = None,
    ) -> None:
        result = await send_safely(
            channel,
            content=content,
            embeds=[embed for _, embed in batch],
            allowed_mentions=discord.AllowedMentions.none(),
        )
        for source in {source for source, _ in batch}:
            await self._report(source, result)


class BurstGate:
    """Lets normal traffic through one by one; during a burst it only counts, then reports."""

    LIMIT = 5  # let through...
    WINDOW = 10.0  # ...every this many seconds
    REPORT_AFTER = 15.0  # seconds gathering before each report

    def __init__(self) -> None:
        self._recent: dict[Hashable, deque[float]] = {}
        self._held: dict[Hashable, int] = {}
        self._reports: dict[Hashable, Callable[[int], Awaitable[object]]] = {}
        self._tasks: dict[Hashable, asyncio.Task[None]] = {}

    def admit(self, key: Hashable, now: float | None = None) -> bool:
        """Whether this one goes through. Ask once per event: every event counts."""
        now = time.monotonic() if now is None else now
        for other, times in list(self._recent.items()):
            while times and now - times[0] >= self.WINDOW:
                times.popleft()
            if not times:
                del self._recent[other]
        # The deque only needs to tell whether there were LIMIT events in the window.
        times = self._recent.setdefault(key, deque(maxlen=self.LIMIT))
        admitted = len(times) < self.LIMIT
        times.append(now)
        return admitted

    def hold(self, key: Hashable, report: Callable[[int], Awaitable[object]]) -> None:
        """Count one that did not go through; ``report`` receives the total."""
        self._held[key] = self._held.get(key, 0) + 1
        self._reports[key] = report
        if key not in self._tasks:
            self._tasks[key] = asyncio.create_task(self._report_later(key))

    async def flush(self) -> None:
        """Report everything that is held, now."""
        for task in self._tasks.values():
            task.cancel()
        self._tasks.clear()
        for key in list(self._held):
            await self._report(key)

    async def close(self) -> None:
        try:
            async with asyncio.timeout(CLOSING_TIME):
                await self.flush()
        except TimeoutError:
            pass

    async def _report_later(self, key: Hashable) -> None:
        await asyncio.sleep(self.REPORT_AFTER)
        del self._tasks[key]
        await self._report(key)

    async def _report(self, key: Hashable) -> None:
        await self._reports.pop(key)(self._held.pop(key))
