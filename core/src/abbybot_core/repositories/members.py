from collections.abc import Collection, Iterator, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime
from itertools import islice

from sqlalchemy import BigInteger, any_, bindparam, func, not_, update
from sqlalchemy.dialects.postgresql import ARRAY, insert
from sqlalchemy.ext.asyncio import AsyncSession

from abbybot_core.db.models import Member

# asyncpg allows 32767 bind parameters per statement; a member row uses 6.
_UPSERT_CHUNK = 2000


@dataclass(frozen=True, slots=True)
class MemberInfo:
    """Member data as reported by Discord."""

    user_id: int
    username: str
    display_name: str
    joined_at: datetime | None = None


def _chunks[T](items: Sequence[T], size: int) -> Iterator[Sequence[T]]:
    iterator = iter(items)
    while chunk := list(islice(iterator, size)):
        yield chunk


class MemberRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert_many(self, guild_id: int, members: Sequence[MemberInfo]) -> int:
        """Insert or refresh members (marking them active). Returns the number of rows."""
        for chunk in _chunks(members, _UPSERT_CHUNK):
            stmt = insert(Member).values(
                [{"guild_id": guild_id, "is_active": True, **asdict(m)} for m in chunk]
            )
            await self._session.execute(
                stmt.on_conflict_do_update(
                    index_elements=[Member.guild_id, Member.user_id],
                    set_={
                        "username": stmt.excluded.username,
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
