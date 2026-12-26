"""What the dashboard knows about users and servers: Discord's data, cached."""

import asyncio
from typing import Any

from abbybot_api.discord import (
    DiscordClient,
    DiscordError,
    DiscordNotFoundError,
    DiscordUnauthorizedError,
)
from abbybot_api.profiles import ProfileOut, profile_from_user
from abbybot_api.snapshots import Lifetime, Snapshots, SnapshotStore
from abbybot_core.permissions import can_configure

MINUTE, HOUR = 60, 3600

PROFILE = Lifetime(fresh=15 * MINUTE, keep=24 * HOUR)
# Also decides access: someone who stops being an administrator keeps it for ``fresh`` seconds,
# or up to ``keep`` while Discord is not answering.
USER_GUILDS = Lifetime(fresh=5 * MINUTE, keep=15 * MINUTE)
GUILD = Lifetime(fresh=10 * MINUTE, keep=24 * HOUR)

SYNC_COOLDOWN = 30  # seconds between manual syncs of one user, whatever they sync
TEST_COOLDOWN = 5  # seconds between test messages of one user


class Directory:
    """Every read has ``refresh``: skip the copy, and fail instead of using an old one."""

    def __init__(self, discord: DiscordClient, store: SnapshotStore) -> None:
        self._discord = discord
        self._store = store
        self._snapshots = Snapshots(store)

    async def profile(
        self, session_id: str, access_token: str, *, refresh: bool = False
    ) -> ProfileOut:
        async def load() -> dict[str, Any]:
            return profile_from_user(await self._discord.current_user(access_token)).model_dump()

        data = await self._snapshots.get(
            f"profile:{session_id}",
            load,
            PROFILE,
            fallback_on=DiscordError,
            never_on=(DiscordUnauthorizedError,),
            refresh=refresh,
        )
        return ProfileOut(**data)

    async def user_guilds(
        self, session_id: str, access_token: str, *, refresh: bool = False
    ) -> list[dict[str, Any]]:
        """Guilds the user owns or administers."""

        async def load() -> list[dict[str, Any]]:
            return [
                {
                    "id": g["id"],
                    "name": g["name"],
                    "icon": g.get("icon"),
                    "banner": g.get("banner"),
                    "members": g.get("approximate_member_count"),
                    "online": g.get("approximate_presence_count"),
                }
                for g in await self._discord.user_guilds(access_token)
                if can_configure(g)
            ]

        guilds: list[dict[str, Any]] = await self._snapshots.get(
            f"guilds:{session_id}",
            load,
            USER_GUILDS,
            fallback_on=DiscordError,
            never_on=(DiscordUnauthorizedError,),
            refresh=refresh,
        )
        return guilds

    async def guild(self, guild_id: int, *, refresh: bool = False) -> dict[str, Any]:
        """``channels``, ``roles`` and the ``bot`` member of a guild. Shared by its admins."""

        async def load() -> dict[str, Any]:
            channels, roles, bot = await asyncio.gather(
                self._discord.guild_channels(guild_id),
                self._discord.guild_roles(guild_id),
                self._discord.bot_member(guild_id),
            )
            return {"channels": channels, "roles": roles, "bot": bot}

        data: dict[str, Any] = await self._snapshots.get(
            f"guild:{guild_id}",
            load,
            GUILD,
            fallback_on=DiscordError,
            never_on=(DiscordNotFoundError,),
            refresh=refresh,
        )
        return data

    async def forget_guild(self, guild_id: int) -> None:
        await self._store.delete(f"guild:{guild_id}")

    async def claim_sync(self, user_id: str) -> int:
        """0 if the user may sync now; otherwise the seconds left to wait."""
        return await self._store.claim(f"sync:{user_id}", SYNC_COOLDOWN)

    async def claim_test(self, user_id: str) -> int:
        """Like ``claim_sync``, for test messages."""
        return await self._store.claim(f"test:{user_id}", TEST_COOLDOWN)

    async def forget_session(self, session_id: str) -> None:
        await self._store.delete(f"profile:{session_id}", f"guilds:{session_id}")
