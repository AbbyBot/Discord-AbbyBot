from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import date

from sqlalchemy import BigInteger, any_, bindparam, delete, func, select, update
from sqlalchemy.dialects.postgresql import ARRAY, insert
from sqlalchemy.ext.asyncio import AsyncSession

from abbybot_core.db.models import Member, MentionCounter, User
from abbybot_core.repositories._util import chunks
from abbybot_core.repositories.history import HistoryRepository
from abbybot_core.repositories.warnings import WarningRepository


@dataclass(frozen=True, slots=True)
class UserInfo:
    """User data as reported by Discord."""

    id: int
    username: str | None = None


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def ensure(self, users: Sequence[UserInfo]) -> None:
        """Create missing users and refresh usernames of participating ones.

        Users who opted out are never updated: their row only remembers that choice.
        """
        rows = list({u.id: {"id": u.id, "username": u.username} for u in users}.values())
        for chunk in chunks(rows):
            stmt = insert(User).values(chunk)
            await self._session.execute(
                stmt.on_conflict_do_update(
                    index_elements=[User.id],
                    set_={
                        "username": func.coalesce(stmt.excluded.username, User.username),
                        "updated_at": func.now(),
                    },
                    where=User.participates.is_(True),
                )
            )

    async def opted_out_ids(self, user_ids: Collection[int]) -> set[int]:
        """Which of ``user_ids`` do not participate."""
        if not user_ids:
            return set()
        ids = bindparam("ids", list(user_ids), type_=ARRAY(BigInteger))
        result = await self._session.scalars(
            select(User.id).where(User.id == any_(ids), User.participates.is_(False))
        )
        return set(result)

    async def participates(self, user_id: int) -> bool:
        """Unknown users participate (participation is opt-out)."""
        value = await self._session.scalar(select(User.participates).where(User.id == user_id))
        return True if value is None else bool(value)

    async def get_birthday(self, user_id: int) -> date | None:
        result: date | None = await self._session.scalar(
            select(User.birthday).where(User.id == user_id, User.participates.is_(True))
        )
        return result

    async def set_birthday(self, user_id: int, birthday: date | None) -> bool:
        """Returns ``False`` if the user does not participate (nothing is stored then)."""
        result = await self._session.execute(
            update(User)
            .where(User.id == user_id, User.participates.is_(True))
            .values(birthday=birthday, updated_at=func.now())
        )
        return bool(result.rowcount)  # type: ignore[attr-defined]

    async def born_on(self, dates: Collection[date]) -> set[int]:
        result = await self._session.scalars(
            select(User.id).where(User.birthday.in_(dates), User.participates.is_(True))
        )
        return set(result)

    async def birthdays_of(self, user_ids: Collection[int]) -> dict[int, date]:
        """The birthdays known among these users."""
        ids = bindparam("ids", list(user_ids), type_=ARRAY(BigInteger))
        result = await self._session.execute(
            select(User.id, User.birthday).where(
                User.id == any_(ids), User.birthday.is_not(None), User.participates.is_(True)
            )
        )
        return {row.id: row.birthday for row in result}

    async def opt_out(self, user_id: int) -> None:
        """Stop participating and erase everything stored about the user except the choice.

        The warnings they received belong to the server that gave them, so they are kept.
        """
        await self.ensure([UserInfo(id=user_id)])
        await self._session.execute(delete(Member).where(Member.user_id == user_id))
        await self._session.execute(delete(MentionCounter).where(MentionCounter.user_id == user_id))
        await HistoryRepository(self._session).forget_user(user_id)
        await WarningRepository(self._session).forget_moderator(user_id)
        await self._session.execute(
            update(User)
            .where(User.id == user_id)
            .values(
                participates=False,
                username=None,
                birthday=None,
                opted_out_at=func.now(),
                updated_at=func.now(),
            )
        )

    async def opt_in(self, user_id: int) -> None:
        await self.ensure([UserInfo(id=user_id)])
        await self._session.execute(
            update(User)
            .where(User.id == user_id)
            .values(participates=True, opted_out_at=None, updated_at=func.now())
        )
