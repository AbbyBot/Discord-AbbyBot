from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import BigInteger, any_, bindparam, func, not_, update
from sqlalchemy.dialects.postgresql import ARRAY, insert
from sqlalchemy.ext.asyncio import AsyncSession

from abbybot_core.db.models import Member
from abbybot_core.repositories._util import chunks


@dataclass(frozen=True, slots=True)
class MemberInfo:
    """Member data as reported by Discord (``username`` is stored on the user, not here)."""

    user_id: int
    username: str
    display_name: str
    joined_at: datetime | None = None


class MemberRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert_many(self, guild_id: int, members: Sequence[MemberInfo]) -> int:
        """Insert or refresh memberships (marking them active). Returns the number of rows.

        The users must already exist (see ``UserRepository.ensure``).
        """
        for chunk in chunks(members):
            stmt = insert(Member).values(
                [
                    {
                        "guild_id": guild_id,
                        "user_id": m.user_id,
                        "display_name": m.display_name,
                        "joined_at": m.joined_at,
                        "is_active": True,
                    }
                    for m in chunk
                ]
            )
            await self._session.execute(
                stmt.on_conflict_do_update(
                    index_elements=[Member.guild_id, Member.user_id],
                    set_={
                        "display_name": stmt.excluded.display_name,
                        "joined_at": func.coalesce(stmt.excluded.joined_at, Member.joined_at),
                        "is_active": True,
                        "updated_at": func.now(),
                    },
                )
            )
        return len(members)

    async def deactivate_missing(self, guild_id: int, present_user_ids: Collection[int]) -> int:
        """Mark as inactive every active member of the guild not in ``present_user_ids``."""
        stmt = update(Member).where(Member.guild_id == guild_id, Member.is_active.is_(True))
        if present_user_ids:
            # One array parameter instead of one parameter per member (large guilds).
            present = bindparam("present", list(present_user_ids), type_=ARRAY(BigInteger))
            stmt = stmt.where(not_(Member.user_id == any_(present)))
        result = await self._session.execute(stmt.values(is_active=False, updated_at=func.now()))
        return int(result.rowcount)  # type: ignore[attr-defined]

    async def deactivate(self, guild_id: int, user_id: int) -> None:
        await self._session.execute(
            update(Member)
            .where(Member.guild_id == guild_id, Member.user_id == user_id)
            .values(is_active=False, updated_at=func.now())
        )
