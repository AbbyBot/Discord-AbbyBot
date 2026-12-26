"""Errors and command usage, as the internal panel shows them."""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum

from abbybot_core import __version__
from abbybot_core.db import Database
from abbybot_core.db.models import ErrorGroup
from abbybot_core.error_reports import ErrorReport
from abbybot_core.repositories.telemetry import TelemetryRepository


class Outcome(StrEnum):
    DONE = "done"
    REFUSED = "refused"  # with an explanation: no permission, too fast, nothing found...
    FAILED = "failed"  # an error of AbbyBot


type UsageKey = tuple[date, str, Outcome]


@dataclass(slots=True)
class RepeatedError:
    """One error, and how many times it happened since the last time it was saved."""

    report: ErrorReport
    at: datetime
    count: int = 0
    guilds: dict[int, int] = field(default_factory=lambda: defaultdict(int))


@dataclass(frozen=True, slots=True)
class AffectedServer:
    id: int
    name: str
    count: int


@dataclass(frozen=True, slots=True)
class ErrorSummary:
    code: str
    source: str
    place: str
    type: str
    detail: str | None
    location: str
    trace: str
    version: str
    count: int
    first_at: datetime
    last_at: datetime
    servers: list[AffectedServer]

    @classmethod
    def of(cls, row: ErrorGroup, servers: list[AffectedServer]) -> "ErrorSummary":
        return cls(
            row.code,
            row.source,
            row.place,
            row.type,
            row.detail,
            row.location,
            row.trace,
            row.version,
            row.count,
            row.first_at,
            row.last_at,
            servers,
        )


@dataclass(frozen=True, slots=True)
class ErrorNews:
    """An error the team does not know about yet."""

    code: str
    place: str
    type: str
    detail: str | None


@dataclass(frozen=True, slots=True)
class CommandTotals:
    command: str
    done: int
    refused: int
    failed: int


class TelemetryService:
    PAGE = 50
    SERVERS_SHOWN = 10
    NEWS = 500

    def __init__(self, database: Database) -> None:
        self._database = database

    async def save(self, usage: Mapping[UsageKey, int], errors: Iterable[RepeatedError]) -> None:
        async with self._database.session() as session:
            telemetry = TelemetryRepository(session)
            # Sorted, so that two processes never wait for each other.
            for (day, command, outcome), count in sorted(usage.items()):
                await telemetry.add_usage(day, command[:100], outcome.value, count)
            for error in sorted(errors, key=lambda e: e.report.code):
                await telemetry.add_error(error.report, __version__, error.count, error.at)
                if error.guilds:
                    await telemetry.add_error_guilds(error.report.code, error.guilds, error.at)

    async def errors(self, *, search: str = "", page: int = 0) -> tuple[int, list[ErrorSummary]]:
        """How many match, and one page of them, the latest first."""
        async with self._database.session() as session:
            telemetry = TelemetryRepository(session)
            total, rows = await telemetry.errors(search.strip(), self.PAGE, page * self.PAGE)
            servers: dict[str, list[AffectedServer]] = defaultdict(list)
            affected = await telemetry.error_guilds([row.code for row in rows])
            for code, guild_id, name, count in affected:
                if len(servers[code]) < self.SERVERS_SHOWN:
                    servers[code].append(AffectedServer(guild_id, name, count))
            return total, [ErrorSummary.of(row, servers[row.code]) for row in rows]

    async def errors_lately(self) -> int:
        """Different errors in the last 24 hours."""
        async with self._database.session() as session:
            return await TelemetryRepository(session).errors_since(timedelta(days=1))

    async def news(self) -> list[ErrorNews]:
        """Errors that are new, or back after a day without them. The latest first."""
        async with self._database.session() as session:
            rows = await TelemetryRepository(session).not_alerted(self.NEWS)
            return [ErrorNews(row.code, row.place, row.type, row.detail) for row in rows]

    async def told(self, codes: Sequence[str]) -> None:
        async with self._database.session() as session:
            await TelemetryRepository(session).set_alerted(codes)

    async def commands(self, days: int) -> list[CommandTotals]:
        """The last ``days``, today included. The most used first."""
        since = datetime.now(UTC).date() - timedelta(days=days - 1)
        counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        async with self._database.session() as session:
            for command, outcome, count in await TelemetryRepository(session).usage(since):
                counts[command][outcome] = int(count)
        totals = [
            CommandTotals(name, *(of[outcome.value] for outcome in Outcome))
            for name, of in counts.items()
        ]
        return sorted(totals, key=lambda c: (-(c.done + c.refused + c.failed), c.command))
