from collections.abc import Sequence
from typing import Any

from sqlalchemy import delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from abbybot_core.db.models import SettingsChange

KEEP_PER_GUILD = 200


class HistoryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, guild_id: int, rows: Sequence[dict[str, Any]]) -> None:
        if not rows:
            return
        await self._session.execute(
            insert(SettingsChange), [{"guild_id": guild_id, **row} for row in rows]
        )
        oldest_kept = (
            select(SettingsChange.id)
            .where(SettingsChange.guild_id == guild_id)
            .order_by(SettingsChange.id.desc())
            .offset(KEEP_PER_GUILD - 1)
            .limit(1)
            .scalar_subquery()
        )
        await self._session.execute(
            delete(SettingsChange)
            .where(SettingsChange.guild_id == guild_id, SettingsChange.id < oldest_kept)
            .execution_options(synchronize_session=False)
        )

    async def latest(self, guild_id: int, limit: int) -> Sequence[SettingsChange]:
        result = await self._session.scalars(
            select(SettingsChange)
            .where(SettingsChange.guild_id == guild_id)
            .order_by(SettingsChange.id.desc())
            .limit(limit)
        )
        return result.all()

    async def forget_user(self, user_id: int) -> None:
        await self._session.execute(
            update(SettingsChange)
            .where(SettingsChange.user_id == user_id)
            .values(user_id=None, user_name=None)
        )
