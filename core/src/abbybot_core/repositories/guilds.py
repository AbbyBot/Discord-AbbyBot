from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import BigInteger, Row, any_, bindparam, func, not_, select, update
from sqlalchemy.dialects.postgresql import ARRAY, insert
from sqlalchemy.ext.asyncio import AsyncSession

from abbybot_core.db.models import Guild


@dataclass(frozen=True, slots=True)
class GuildInfo:
    """Guild data as reported by Discord."""

    id: int
    name: str
    owner_id: int
    member_count: int


_SETTINGS_COLUMNS = (Guild.id, Guild.locale, Guild.events_enabled, Guild.settings)
# (id, locale, events_enabled, settings)
SettingsRow = Row[int, str, bool, dict[str, Any]]


class GuildRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_settings(self, guild_id: int, *, lock: bool = False) -> SettingsRow | None:
        """``(id, locale, events_enabled, settings)`` of an active guild, or ``None``.

        ``lock`` keeps others from changing it until the transaction ends.
        """
        query = select(*_SETTINGS_COLUMNS).where(Guild.id == guild_id, Guild.left_at.is_(None))
        if lock:
            query = query.with_for_update()
        return (await self._session.execute(query)).one_or_none()

    async def upsert(self, info: GuildInfo) -> SettingsRow:
        """Insert or refresh a guild, keeping its settings. Re-activates guilds that were left."""
        values = {
            "id": info.id,
            "name": info.name,
            "owner_id": info.owner_id,
            "member_count": info.member_count,
        }
        insert_stmt = insert(Guild).values(values)
        stmt = insert_stmt.on_conflict_do_update(
            index_elements=[Guild.id],
            set_={
                "name": insert_stmt.excluded.name,
                "owner_id": insert_stmt.excluded.owner_id,
                "member_count": insert_stmt.excluded.member_count,
                "left_at": None,
                "updated_at": func.now(),
            },
        ).returning(*_SETTINGS_COLUMNS)
        return (await self._session.execute(stmt)).one()

    async def mark_left(self, guild_id: int) -> None:
        """Keeps the first date: a blocked server that insists must not delay its clean-up."""
        await self._session.execute(
            update(Guild)
            .where(Guild.id == guild_id, Guild.left_at.is_(None))
            .values(left_at=func.now())
        )

    async def mark_left_except(self, present: Collection[int]) -> int:
        """Mark as left every active guild not in ``present``. Returns how many."""
        ids = bindparam("present", list(present), type_=ARRAY(BigInteger))
        result = await self._session.execute(
            update(Guild)
            .where(Guild.left_at.is_(None), not_(Guild.id == any_(ids)))
            .values(left_at=func.now())
        )
        return int(result.rowcount)  # type: ignore[attr-defined]

    async def active_ids(self, guild_ids: Iterable[int]) -> set[int]:
        """Which of these guilds AbbyBot is currently in."""
        result = await self._session.scalars(
            select(Guild.id).where(Guild.id.in_(list(guild_ids)), Guild.left_at.is_(None))
        )
        return set(result)

    async def totals(self) -> tuple[int, int]:
        """How many guilds AbbyBot is in, and how many members they have together."""
        result = await self._session.execute(
            select(func.count(), func.coalesce(func.sum(Guild.member_count), 0)).where(
                Guild.left_at.is_(None)
            )
        )
        servers, members = result.one()
        return int(servers), int(members)

    async def celebrating(self) -> Sequence[Row[int, str, dict[str, Any], date | None]]:
        """``(id, locale, settings, birthdays_on)`` of the guilds that celebrate birthdays."""
        result = await self._session.execute(
            select(Guild.id, Guild.locale, Guild.settings, Guild.birthdays_on).where(
                Guild.left_at.is_(None), Guild.settings.contains({"birthday": {"enabled": True}})
            )
        )
        return result.all()

    async def claim_birthdays(self, guild_id: int, today: date) -> bool:
        """Only the first caller of each day gets ``True``."""
        result = await self._session.execute(
            update(Guild)
            .where(Guild.id == guild_id, Guild.birthdays_on.is_distinct_from(today))
            .values(birthdays_on=today)
        )
        return bool(result.rowcount)  # type: ignore[attr-defined]

    async def update_settings(
        self, guild_id: int, *, modules: dict[str, Any] | None = None, **values: object
    ) -> SettingsRow | None:
        """Update an active guild. Returns the new settings or ``None``.

        ``values`` are columns. ``modules`` are merged into the ``settings`` JSON by the database,
        so concurrent updates of different modules do not overwrite each other.
        """
        if modules:
            values["settings"] = Guild.settings.concat(modules)
        result = await self._session.execute(
            update(Guild)
            .where(Guild.id == guild_id, Guild.left_at.is_(None))
            .values(**values, updated_at=func.now())
            .returning(*_SETTINGS_COLUMNS)
        )
        return result.one_or_none()
