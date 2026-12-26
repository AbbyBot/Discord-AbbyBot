"""Keeps guilds and memberships in the database in sync with Discord."""

import logging

import discord
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.cogs.departures import leave_if_blocked
from abbybot_bot.ui.convert import guild_info, member_info

log = logging.getLogger(__name__)


class GuildSync(commands.Cog):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot
        self._initial_sync_done = False

    async def sync_guild(self, guild: discord.Guild) -> None:
        members = [member_info(m) for m in guild.members if not m.bot]
        result = await self.bot.services.members.sync_guild(guild_info(guild), members)
        log.info(
            "Synced guild %s (%s): %d members, %d deactivated, %d not participating",
            guild.name,
            guild.id,
            result.upserted,
            result.deactivated,
            result.skipped,
        )

    async def _forget_missing_guilds(self) -> None:
        # With explicit shards this process only sees some of the guilds. And an empty list is
        # more likely a problem than AbbyBot having been removed from everywhere.
        if self.bot.shard_ids is not None or not self.bot.guilds:
            return
        try:
            missing = await self.bot.services.guilds.mark_missing([g.id for g in self.bot.guilds])
        except Exception:
            log.exception("Could not look for guilds AbbyBot is no longer in")
            return
        if missing:
            log.info("Removed from %d guilds while offline", missing)

    @commands.Cog.listener()
    async def on_ready(self) -> None:
        # on_ready fires again after reconnects; the full sync only needs to run once.
        if self._initial_sync_done:
            return
        self._initial_sync_done = True
        await self._forget_missing_guilds()
        for guild in list(self.bot.guilds):  # it changes when she leaves one
            try:
                if not await leave_if_blocked(self.bot, guild):
                    await self.sync_guild(guild)
            except Exception:
                log.exception(
                    "Initial sync failed for guild %s", guild.id, extra={"guild_id": guild.id}
                )

    @commands.Cog.listener()
    async def on_guild_join(self, guild: discord.Guild) -> None:
        log.info("Joined guild %s (%s)", guild.name, guild.id)
        if not await leave_if_blocked(self.bot, guild):
            await self.sync_guild(guild)

    @commands.Cog.listener()
    async def on_guild_remove(self, guild: discord.Guild) -> None:
        log.info("Removed from guild %s (%s)", guild.name, guild.id)
        await self.bot.services.guilds.mark_left(guild.id)

    @commands.Cog.listener()
    async def on_guild_update(self, before: discord.Guild, after: discord.Guild) -> None:
        if (before.name, before.owner_id) != (after.name, after.owner_id):
            await self.bot.services.guilds.register(guild_info(after))

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        if not member.bot:
            await self.bot.services.guilds.get_or_register(guild_info(member.guild))
            await self.bot.services.members.member_joined(member.guild.id, member_info(member))

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member) -> None:
        if not member.bot:
            await self.bot.services.members.member_left(member.guild.id, member.id)

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member) -> None:
        if not after.bot and (before.display_name, before.name) != (after.display_name, after.name):
            await self.bot.services.members.member_joined(after.guild.id, member_info(after))


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(GuildSync(bot))
