"""How AbbyBot is doing as a whole, for the people who run her.

Only about servers and totals. Nothing here may tell what a person did, or list the members of a
server: that is what the privacy policy promises.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from abbybot_core.db import Database
from abbybot_core.db.models import Guild, JobStatus
from abbybot_core.guild_config import GuildConfig
from abbybot_core.repositories.operations import OperationsRepository
from abbybot_core.services.maintenance import KEEP_IMAGE_JOBS


@dataclass(frozen=True, slots=True)
class Totals:
    servers: int
    members: int
    joined_lately: int  # in the last 7 days
    left: int  # their data has not been deleted yet
    languages: dict[str, int]  # locale -> active servers


@dataclass(frozen=True, slots=True)
class ServerSummary:
    id: int
    name: str
    owner_id: int
    members: int
    locale: str
    joined_at: datetime
    left_at: datetime | None
    modules: list[str]  # the fields of GuildConfig that are turned on

    @classmethod
    def of(cls, row: Guild) -> "ServerSummary":
        return cls(
            row.id,
            row.name,
            row.owner_id,
            row.member_count,
            row.locale,
            row.joined_at,
            row.left_at,
            _active_modules(GuildConfig.parse(row.settings)),
        )


def _active_modules(config: GuildConfig) -> list[str]:
    on = [name for name in GuildConfig.model_fields if getattr(config, name).enabled]
    if config.welcome.dm_enabled and "welcome" not in on:
        on.insert(0, "welcome")
    return on


@dataclass(frozen=True, slots=True)
class ImageJobTotals:
    """The /image jobs of the last 24 hours. They are deleted after that."""

    waiting: int
    running: int
    done: int
    failed: dict[str, int]  # by reason
    seconds: float | None  # on average, of those that went well


class OperationsService:
    PAGE = 50

    def __init__(self, database: Database) -> None:
        self._database = database

    async def totals(self) -> Totals:
        async with self._database.session() as session:
            operations = OperationsRepository(session)
            servers, members, joined, left = await operations.totals()
            return Totals(servers, members, joined, left, await operations.languages())

    async def image_jobs(self) -> ImageJobTotals:
        counts: Counter[JobStatus] = Counter()
        failed: Counter[str] = Counter()
        async with self._database.session() as session:
            operations = OperationsRepository(session)
            for status, error, count in await operations.image_jobs(KEEP_IMAGE_JOBS):
                counts[status] += count
                if status is JobStatus.FAILED:
                    failed[error or "unknown"] += count
            seconds = await operations.image_seconds(KEEP_IMAGE_JOBS)
        return ImageJobTotals(
            waiting=counts[JobStatus.QUEUED],
            running=counts[JobStatus.RUNNING],
            done=counts[JobStatus.SUCCEEDED],
            failed=dict(failed),
            seconds=seconds,
        )

    async def server(self, guild_id: int) -> ServerSummary | None:
        async with self._database.session() as session:
            row = await OperationsRepository(session).server(guild_id)
            return None if row is None else ServerSummary.of(row)

    async def servers(
        self, *, search: str = "", left: bool = False, page: int = 0
    ) -> tuple[int, list[ServerSummary]]:
        """How many match, and one page of them, the largest first."""
        async with self._database.session() as session:
            total, rows = await OperationsRepository(session).servers(
                search=search.strip(), left=left, limit=self.PAGE, offset=page * self.PAGE
            )
            return total, [ServerSummary.of(row) for row in rows]
