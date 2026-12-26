from collections.abc import Sequence

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from abbybot_core.db.models import MemberWarning


class WarningRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, warning: MemberWarning) -> None:
        self._session.add(warning)
        await self._session.flush()

    async def count(self, guild_id: int, user_id: int) -> int:
        query = select(func.count()).where(
            MemberWarning.guild_id == guild_id, MemberWarning.user_id == user_id
        )
        return await self._session.scalar(query) or 0

    async def latest(
        self, guild_id: int, user_id: int | None, limit: int
    ) -> Sequence[MemberWarning]:
        query = select(MemberWarning).where(MemberWarning.guild_id == guild_id)
        if user_id is not None:
            query = query.where(MemberWarning.user_id == user_id)
        result = await self._session.scalars(query.order_by(MemberWarning.id.desc()).limit(limit))
        return result.all()

    async def remove(self, guild_id: int, warning_id: int) -> MemberWarning | None:
        warning: MemberWarning | None = await self._session.scalar(
            delete(MemberWarning)
            .where(MemberWarning.guild_id == guild_id, MemberWarning.id == warning_id)
            .returning(MemberWarning)
        )
        return warning

    async def forget_moderator(self, user_id: int) -> None:
        await self._session.execute(
            update(MemberWarning)
            .where(MemberWarning.moderator_id == user_id)
            .values(moderator_id=None, moderator_name=None)
        )
