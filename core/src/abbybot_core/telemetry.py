"""Collects errors and command usage in each process, and saves them every few seconds.

Any error logged with its traceback is collected, so nothing else has to know about this. To say
more about it, log it with ``extra={"place": ..., "guild_id": ...}``.
"""

import asyncio
import logging
from collections import Counter
from datetime import UTC, datetime

from abbybot_core.db import Database
from abbybot_core.error_reports import ErrorReport, describe_error
from abbybot_core.services.telemetry import Outcome, RepeatedError, TelemetryService, UsageKey

log = logging.getLogger(__name__)

SAVE_EVERY = 15.0  # seconds
MAX_ERRORS = 200  # different ones waiting to be saved
# discord.py logs these as errors, but losing the connection now and then is normal.
_ROUTINE = ("Attempting a reconnect", "Failed to connect for shard_id")


class Telemetry(logging.Handler):
    def __init__(self, database: Database, source: str) -> None:
        super().__init__(logging.ERROR)
        self._service = TelemetryService(database)
        self._source = source
        self._usage: Counter[UsageKey] = Counter()
        self._errors: dict[str, RepeatedError] = {}
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        logging.getLogger().addHandler(self)
        self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        logging.getLogger().removeHandler(self)
        if self._task is not None:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None
            await self.save()

    # --- collecting -------------------------------------------------------------------------------

    def count(self, command: str, outcome: Outcome) -> None:
        self._usage[(datetime.now(UTC).date(), command, outcome)] += 1

    def emit(self, record: logging.LogRecord) -> None:
        """Called by ``logging`` from any thread, holding this handler's lock."""
        error = record.exc_info[1] if record.exc_info else None
        if error is None or str(record.msg).startswith(_ROUTINE):
            return
        try:
            report = getattr(record, "report", None)
            if not isinstance(report, ErrorReport):
                report = describe_error(
                    error,
                    source=self._source,
                    place=getattr(record, "place", record.name),
                    guild_id=getattr(record, "guild_id", None),
                )
            at = datetime.fromtimestamp(record.created, UTC)
            self._add(RepeatedError(report, at, 1, {report.guild_id: 1} if report.guild_id else {}))
        except Exception:
            self.handleError(record)

    def _add(self, new: RepeatedError) -> None:
        known = self._errors.get(new.report.code)
        if known is None:
            if len(self._errors) >= MAX_ERRORS:
                return
            known = self._errors[new.report.code] = RepeatedError(new.report, new.at)
        if new.at >= known.at:
            known.report, known.at = new.report, new.at
        known.count += new.count
        for guild_id, count in new.guilds.items():
            known.guilds[guild_id] += count

    # --- saving -----------------------------------------------------------------------------------

    async def save(self) -> None:
        self.acquire()
        usage, errors = self._usage, self._errors
        self._usage, self._errors = Counter(), {}
        self.release()
        if not usage and not errors:
            return
        try:
            await self._service.save(usage, errors.values())
        except Exception as error:
            # A warning, not an error: it would come back here.
            log.warning("Could not save the telemetry, trying again later: %s", type(error))
            self._usage.update(usage)
            self.acquire()
            for pending in errors.values():
                self._add(pending)
            self.release()

    async def _run(self) -> None:
        while True:
            await asyncio.sleep(SAVE_EVERY)
            await self.save()
