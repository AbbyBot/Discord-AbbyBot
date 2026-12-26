from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import Row, and_, delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from abbybot_core.db.models import CommandUsage, ErrorGroup, ErrorGuild, Guild
from abbybot_core.error_reports import ErrorReport

# An error is news again when it comes back after this long.
QUIET = timedelta(days=1)


class TelemetryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # --- writing ----------------------------------------------------------------------------------

    async def add_usage(self, day: date, command: str, outcome: str, count: int) -> None:
        stmt = insert(CommandUsage).values(day=day, command=command, outcome=outcome, count=count)
        await self._session.execute(
            stmt.on_conflict_do_update(
                index_elements=[CommandUsage.day, CommandUsage.command, CommandUsage.outcome],
                set_={"count": CommandUsage.count + stmt.excluded.count},
            )
        )

    async def add_error(self, report: ErrorReport, version: str, count: int, at: datetime) -> None:
        latest = {
            "detail": report.detail,
            "location": report.location,
            "trace": report.trace,
            "version": version,
            "last_at": at,
        }
        await self._session.execute(
            insert(ErrorGroup)
            .values(
                code=report.code,
                source=report.source,
                place=report.place,
                type=report.type,
                count=count,
                first_at=at,
                alerted=False,
                **latest,
            )
            .on_conflict_do_update(
                index_elements=[ErrorGroup.code],
                set_={
                    **latest,
                    "count": ErrorGroup.count + count,
                    "alerted": and_(ErrorGroup.alerted, ErrorGroup.last_at > at - QUIET),
                },
            )
        )

    async def add_error_guilds(self, code: str, guilds: Mapping[int, int], at: datetime) -> None:
        """Servers AbbyBot does not know (she may have just left) are skipped."""
        known = await self._session.scalars(select(Guild.id).where(Guild.id.in_(list(guilds))))
        for guild_id in sorted(known):
            count = guilds[guild_id]
            await self._session.execute(
                insert(ErrorGuild)
                .values(code=code, guild_id=guild_id, count=count, last_at=at)
                .on_conflict_do_update(
                    index_elements=[ErrorGuild.code, ErrorGuild.guild_id],
                    set_={"count": ErrorGuild.count + count, "last_at": at},
                )
            )

    # --- reading ----------------------------------------------------------------------------------

    async def usage(self, since: date) -> Sequence[Row[str, str, int]]:
        """``(command, outcome, count)``."""
        result = await self._session.execute(
            select(CommandUsage.command, CommandUsage.outcome, func.sum(CommandUsage.count))
            .where(CommandUsage.day >= since)
            .group_by(CommandUsage.command, CommandUsage.outcome)
        )
        return result.all()

    async def errors(
        self, search: str, limit: int, offset: int
    ) -> tuple[int, Sequence[ErrorGroup]]:
        columns: Sequence[Any] = (ErrorGroup.code, ErrorGroup.place, ErrorGroup.type)
        matches = or_(*(column.icontains(search, autoescape=True) for column in columns))
        total = await self._session.scalar(
            select(func.count()).select_from(ErrorGroup).where(matches)
        )
        rows = await self._session.scalars(
            select(ErrorGroup)
            .where(matches)
            .order_by(ErrorGroup.last_at.desc(), ErrorGroup.code)
            .limit(limit)
            .offset(offset)
        )
        return total or 0, rows.all()

    async def error_guilds(self, codes: Sequence[str]) -> Sequence[Row[str, int, str, int]]:
        """``(code, guild ID, guild name, count)``, the most affected first."""
        result = await self._session.execute(
            select(ErrorGuild.code, Guild.id, Guild.name, ErrorGuild.count)
            .join(Guild, Guild.id == ErrorGuild.guild_id)
            .where(ErrorGuild.code.in_(codes))
            .order_by(ErrorGuild.count.desc(), Guild.id)
        )
        return result.all()

    async def errors_since(self, since: timedelta) -> int:
        count = await self._session.scalar(
            select(func.count())
            .select_from(ErrorGroup)
            .where(ErrorGroup.last_at > func.now() - since)
        )
        return count or 0

    async def not_alerted(self, limit: int) -> Sequence[ErrorGroup]:
        rows = await self._session.scalars(
            select(ErrorGroup)
            .where(ErrorGroup.alerted.is_(False))
            .order_by(ErrorGroup.last_at.desc(), ErrorGroup.code)
            .limit(limit)
        )
        return rows.all()

    async def set_alerted(self, codes: Sequence[str]) -> None:
        await self._session.execute(
            update(ErrorGroup)
            .where(ErrorGroup.code.in_(codes))
            .values(alerted=True)
            .execution_options(synchronize_session=False)
        )

    # --- forgetting -------------------------------------------------------------------------------

    async def forget(self, *, errors: timedelta, usage: timedelta) -> None:
        await self._session.execute(
            delete(ErrorGroup)
            .where(ErrorGroup.last_at < func.now() - errors)
            .execution_options(synchronize_session=False)
        )
        await self._session.execute(
            delete(ErrorGuild)
            .where(ErrorGuild.last_at < func.now() - errors)
            .execution_options(synchronize_session=False)
        )
        await self._session.execute(
            delete(CommandUsage)
            .where(CommandUsage.day < func.current_date() - usage.days)
            .execution_options(synchronize_session=False)
        )
