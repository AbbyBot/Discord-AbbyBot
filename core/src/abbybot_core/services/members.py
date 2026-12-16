"""Keeps the member list of each guild in sync with Discord."""

from collections.abc import Sequence
from dataclasses import dataclass

from abbybot_core.db import Database
from abbybot_core.repositories import GuildInfo, GuildRepository, MemberInfo, MemberRepository


@dataclass(frozen=True, slots=True)
class SyncResult:
    upserted: int
    deactivated: int


class MemberService:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def sync_guild(self, guild: GuildInfo, members: Sequence[MemberInfo]) -> SyncResult:
        """Full sync of a guild: refresh it, upsert current members, deactivate the rest.

        Runs in one transaction, in a few bulk statements regardless of the guild size.
        """
        async with self._database.session() as session:
            await GuildRepository(session).upsert(guild)
            repo = MemberRepository(session)
            upserted = await repo.upsert_many(guild.id, members)
            deactivated = await repo.deactivate_missing(guild.id, {m.user_id for m in members})
        return SyncResult(upserted=upserted, deactivated=deactivated)

    async def member_joined(self, guild_id: int, member: MemberInfo) -> None:
        """Also used when a member changes their name: the upsert refreshes it."""
        async with self._database.session() as session:
            await MemberRepository(session).upsert_many(guild_id, [member])

    async def member_left(self, guild_id: int, user_id: int) -> None:
        async with self._database.session() as session:
            await MemberRepository(session).deactivate(guild_id, user_id)
