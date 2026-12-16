from datetime import timedelta

from sqlalchemy import case, func, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from abbybot_core.db.models import MentionCounter


class MentionCounterRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def increment(self, guild_id: int, user_id: int, *, decay_after: timedelta) -> int:
        """Atomically count a mention and return the new count.

        The count starts over when the previous mention is older than ``decay_after``. A single
        statement keeps this correct when several bot processes handle mentions concurrently.
        """
        insert_stmt = insert(MentionCounter).values(guild_id=guild_id, user_id=user_id, count=1)
        stmt = insert_stmt.on_conflict_do_update(
            index_elements=[MentionCounter.guild_id, MentionCounter.user_id],
            set_={
                "count": case(
                    (MentionCounter.last_mention_at < func.now() - decay_after, 1),
                    else_=MentionCounter.count + 1,
                ),
                "last_mention_at": func.now(),
            },
        ).returning(MentionCounter.count)
        count: int = (await self._session.execute(stmt)).scalar_one()
        return count

    async def reset(self, guild_id: int, user_id: int) -> None:
        await self._session.execute(
            update(MentionCounter)
            .where(MentionCounter.guild_id == guild_id, MentionCounter.user_id == user_id)
            .values(count=0)
        )
