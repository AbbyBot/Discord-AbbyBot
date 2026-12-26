"""Warnings moderators give to members of a guild."""

from dataclasses import dataclass
from datetime import datetime

from abbybot_core.db import Database
from abbybot_core.db.models import MemberWarning
from abbybot_core.repositories.warnings import WarningRepository
from abbybot_core.services.guilds import Actor


@dataclass(frozen=True, slots=True)
class WarningEntry:
    id: int
    user_id: int
    user_name: str
    moderator_id: int | None
    moderator_name: str | None
    reason: str | None
    at: datetime

    @classmethod
    def of(cls, row: MemberWarning) -> "WarningEntry":
        return cls(
            row.id,
            row.user_id,
            row.user_name,
            row.moderator_id,
            row.moderator_name,
            row.reason,
            row.created_at,
        )


class WarningService:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def warn(self, guild_id: int, member: Actor, moderator: Actor, reason: str | None) -> int:
        """Returns how many warnings the member has now. The guild must be registered."""
        async with self._database.session() as session:
            warnings = WarningRepository(session)
            await warnings.add(
                MemberWarning(
                    guild_id=guild_id,
                    user_id=member.id,
                    user_name=member.name[:100],
                    moderator_id=moderator.id,
                    moderator_name=moderator.name[:100],
                    reason=reason,
                )
            )
            return await warnings.count(guild_id, member.id)

    async def count(self, guild_id: int, user_id: int) -> int:
        async with self._database.session() as session:
            return await WarningRepository(session).count(guild_id, user_id)

    async def latest(
        self, guild_id: int, user_id: int | None = None, *, limit: int = 100
    ) -> list[WarningEntry]:
        """Newest first, of one member or of everyone."""
        async with self._database.session() as session:
            rows = await WarningRepository(session).latest(guild_id, user_id, limit)
            return [WarningEntry.of(row) for row in rows]

    async def remove(self, guild_id: int, warning_id: int) -> WarningEntry | None:
        """Returns the removed warning, or ``None`` if this guild has none with that number."""
        async with self._database.session() as session:
            row = await WarningRepository(session).remove(guild_id, warning_id)
            return None if row is None else WarningEntry.of(row)
