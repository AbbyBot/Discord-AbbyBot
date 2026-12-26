from collections.abc import Collection, Sequence
from datetime import timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from abbybot_core.db.models import AdminAction, BlockedGuild


class OversightRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # --- blocked servers --------------------------------------------------------------------------

    async def block(self, guild_id: int, name: str, reason: str) -> None:
        values = {"name": name, "reason": reason}
        await self._session.execute(
            insert(BlockedGuild)
            .values(guild_id=guild_id, **values)
            .on_conflict_do_update(index_elements=[BlockedGuild.guild_id], set_=values)
        )

    async def unblock(self, guild_id: int) -> str | None:
        """Returns the name of the server, or ``None`` if it was not blocked."""
        name: str | None = await self._session.scalar(
            delete(BlockedGuild)
            .where(BlockedGuild.guild_id == guild_id)
            .returning(BlockedGuild.name)
        )
        return name

    async def blocked_among(self, guild_ids: Collection[int]) -> set[int]:
        rows = await self._session.scalars(
            select(BlockedGuild.guild_id).where(BlockedGuild.guild_id.in_(list(guild_ids)))
        )
        return set(rows)

    async def blocked(self) -> Sequence[BlockedGuild]:
        rows = await self._session.scalars(
            select(BlockedGuild).order_by(BlockedGuild.blocked_at.desc(), BlockedGuild.guild_id)
        )
        return rows.all()

    # --- history ----------------------------------------------------------------------------------

    async def add_action(self, **values: object) -> int:
        action_id: int = (
            await self._session.execute(
                insert(AdminAction).values(**values).returning(AdminAction.id)
            )
        ).scalar_one()
        return action_id

    async def set_outcome(self, action_id: int, outcome: str) -> None:
        await self._session.execute(
            update(AdminAction).where(AdminAction.id == action_id).values(outcome=outcome)
        )

    async def settle(self, guild_id: int, before: str, after: str) -> None:
        await self._session.execute(
            update(AdminAction)
            .where(AdminAction.guild_id == guild_id, AdminAction.outcome == before)
            .values(outcome=after)
        )

    async def actions(self, limit: int, offset: int) -> tuple[int, Sequence[AdminAction]]:
        total = await self._session.scalar(select(func.count()).select_from(AdminAction))
        rows = await self._session.scalars(
            select(AdminAction).order_by(AdminAction.id.desc()).limit(limit).offset(offset)
        )
        return total or 0, rows.all()

    async def forget_actions(self, before: timedelta) -> None:
        await self._session.execute(
            delete(AdminAction)
            .where(AdminAction.created_at < func.now() - before)
            .execution_options(synchronize_session=False)
        )
