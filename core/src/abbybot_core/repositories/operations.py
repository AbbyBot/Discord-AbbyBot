from collections.abc import Sequence
from datetime import timedelta

from sqlalchemy import ColumnElement, Row, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from abbybot_core.db.models import Guild, ImageJob, JobStatus

LATELY = timedelta(days=7)
_ACTIVE = Guild.left_at.is_(None)


class OperationsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def totals(self) -> tuple[int, int, int, int]:
        """``(servers, members, joined lately, left)``. The first three, of active servers."""
        result = await self._session.execute(
            select(
                func.count().filter(_ACTIVE),
                func.coalesce(func.sum(Guild.member_count).filter(_ACTIVE), 0),
                func.count().filter(_ACTIVE, Guild.joined_at > func.now() - LATELY),
                func.count().filter(Guild.left_at.is_not(None)),
            )
        )
        servers, members, joined, left = result.one()
        return int(servers), int(members), int(joined), int(left)

    async def languages(self) -> dict[str, int]:
        result = await self._session.execute(
            select(Guild.locale, func.count()).where(_ACTIVE).group_by(Guild.locale)
        )
        return {locale: count for locale, count in result.all()}

    async def image_jobs(self, within: timedelta) -> Sequence[Row[JobStatus, str | None, int]]:
        """``(status, error, count)``."""
        result = await self._session.execute(
            select(ImageJob.status, ImageJob.error, func.count())
            .where(ImageJob.created_at > func.now() - within)
            .group_by(ImageJob.status, ImageJob.error)
        )
        return result.all()

    async def image_seconds(self, within: timedelta) -> float | None:
        """How long the jobs that went well took on average, waiting included."""
        seconds = await self._session.scalar(
            select(
                func.avg(func.extract("epoch", ImageJob.finished_at - ImageJob.created_at))
            ).where(
                ImageJob.status == JobStatus.SUCCEEDED, ImageJob.created_at > func.now() - within
            )
        )
        return None if seconds is None else float(seconds)

    async def server(self, guild_id: int) -> Guild | None:
        return await self._session.get(Guild, guild_id)

    async def servers(
        self, *, search: str, left: bool, limit: int, offset: int
    ) -> tuple[int, Sequence[Guild]]:
        conditions: list[ColumnElement[bool]] = [Guild.left_at.is_not(None) if left else _ACTIVE]
        if search:
            matches = [Guild.name.icontains(search, autoescape=True)]
            if search.isascii() and search.isdigit() and int(search) < 2**63:
                matches += [Guild.id == int(search), Guild.owner_id == int(search)]
            conditions.append(or_(*matches))
        total = await self._session.scalar(
            select(func.count()).select_from(Guild).where(*conditions)
        )
        rows = await self._session.scalars(
            select(Guild)
            .where(*conditions)
            .order_by(Guild.member_count.desc(), Guild.id)
            .limit(limit)
            .offset(offset)
        )
        return total or 0, rows.all()
