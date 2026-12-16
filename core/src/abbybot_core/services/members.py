"""Keeps guild memberships in sync with Discord, for users who participate."""

from collections.abc import Sequence
from dataclasses import dataclass

from abbybot_core.db import Database
from abbybot_core.repositories import (
    GuildInfo,
    GuildRepository,
    MemberInfo,
    MemberRepository,
    UserInfo,
    UserRepository,
)


@dataclass(frozen=True, slots=True)
class SyncResult:
    upserted: int
    deactivated: int
    skipped: int  # users who do not participate


class MemberService:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def sync_guild(self, guild: GuildInfo, members: Sequence[MemberInfo]) -> SyncResult:
        """Full sync of a guild: refresh it, upsert participating members, deactivate the rest.

        Runs in one transaction, in a few bulk statements regardless of the guild size.
        """
        async with self._database.session() as session:
            await GuildRepository(session).upsert(guild)
            users = UserRepository(session)
            opted_out = await users.opted_out_ids([m.user_id for m in members])
            participating = [m for m in members if m.user_id not in opted_out]
            await users.ensure([UserInfo(id=m.user_id, username=m.username) for m in participating])

            memberships = MemberRepository(session)
            upserted = await memberships.upsert_many(guild.id, participating)
            deactivated = await memberships.deactivate_missing(
                guild.id, {m.user_id for m in participating}
            )
        return SyncResult(upserted=upserted, deactivated=deactivated, skipped=len(opted_out))

    async def member_joined(self, guild_id: int, member: MemberInfo) -> bool:
        """Store a membership (also used for name changes). ``False`` if the user opted out."""
        async with self._database.session() as session:
            users = UserRepository(session)
            if not await users.participates(member.user_id):
                return False
            await users.ensure([UserInfo(id=member.user_id, username=member.username)])
            await MemberRepository(session).upsert_many(guild_id, [member])
        return True

    async def member_left(self, guild_id: int, user_id: int) -> None:
        async with self._database.session() as session:
            await MemberRepository(session).deactivate(guild_id, user_id)
