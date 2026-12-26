"""Signs of life: for the dashboard, for Docker, and to not stay frozen forever.

``python -m abbybot_bot.heartbeat`` tells whether the bot of this machine is connected (exit code
0) or not (1). Docker uses it as its health check.
"""

import asyncio
import faulthandler
import logging
import math
import os
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from abbybot_core.status import BEAT_INTERVAL, EXPIRES_AFTER, BotStatus, StatusBoard

if TYPE_CHECKING:
    from abbybot_bot.bot import AbbyBot

log = logging.getLogger(__name__)

ALIVE_FILE = Path(tempfile.gettempdir()) / "abbybot-bot.alive"
FROZEN_AFTER = 120.0  # seconds without the event loop running


def _exit_frozen() -> None:
    """End the process at once: nothing that needs the event loop would work."""
    log.critical("AbbyBot froze for %.0f s: stopping so she can be restarted", FROZEN_AFTER)
    faulthandler.dump_traceback(all_threads=True)
    logging.shutdown()
    os._exit(1)


class StoppedAbruptlyError(Exception):
    """The previous time, AbbyBot ended without saying goodbye: she crashed, froze or was killed."""


class Watchdog:
    """A thread that notices when the event loop stops running."""

    def __init__(
        self, on_frozen: Callable[[], None] = _exit_frozen, *, limit: float = FROZEN_AFTER
    ) -> None:
        self._on_frozen = on_frozen
        self._limit = limit
        self._last = time.monotonic()
        self._stopped = threading.Event()
        self._thread = threading.Thread(target=self._watch, name="watchdog", daemon=True)

    def start(self) -> None:
        self.beat()
        self._thread.start()

    def beat(self) -> None:
        self._last = time.monotonic()

    def stop(self) -> None:
        self._stopped.set()

    def _watch(self) -> None:
        while not self._stopped.wait(self._limit / 10):
            if time.monotonic() - self._last > self._limit:
                self._on_frozen()
                return


class Heartbeat:
    def __init__(self, bot: "AbbyBot", board: StatusBoard) -> None:
        self._bot = bot
        self._board = board
        self._watchdog = Watchdog()
        self._task: asyncio.Task[None] | None = None

    async def check_last_stop(self) -> None:
        """Report that she did not stop on purpose. Only noticed if she comes back soon."""
        try:
            still_announced = await self._board.read() is not None
        except Exception as error:
            log.debug("Could not read the bot status: %r", error)
            return
        if still_announced:
            log.error(
                "AbbyBot stopped abruptly the last time",
                exc_info=StoppedAbruptlyError(),
                extra={"place": "restart"},
            )

    def start(self) -> None:
        self._watchdog.start()
        self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        self._watchdog.stop()
        if self._task is not None:
            self._task.cancel()
            self._task = None
            ALIVE_FILE.unlink(missing_ok=True)
            await self._board.withdraw()

    def _connected(self) -> bool:
        shards = self._bot.shards.values()
        return self._bot.is_ready() and any(not shard.is_closed() for shard in shards)

    async def beat(self) -> None:
        """Announce the bot, unless she is not connected: then the announcement expires."""
        if not self._connected():
            return
        latency = self._bot.latency
        await self._board.announce(
            BotStatus(round(latency * 1000) if math.isfinite(latency) else None)
        )
        try:
            ALIVE_FILE.touch()
        except OSError as error:
            log.debug("Could not touch %s: %r", ALIVE_FILE, error)

    async def _run(self) -> None:
        while True:
            self._watchdog.beat()
            try:
                await self.beat()
            except Exception:
                log.exception("Heartbeat failed")
            await asyncio.sleep(BEAT_INTERVAL if self._bot.is_ready() else 1)


def main() -> None:
    try:
        age = time.time() - ALIVE_FILE.stat().st_mtime
    except FileNotFoundError:
        sys.exit("AbbyBot is not connected")
    if age > EXPIRES_AFTER:
        sys.exit(f"AbbyBot has not been connected for {age:.0f} s")


if __name__ == "__main__":
    main()
