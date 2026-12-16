"""Owner-only maintenance commands, invoked by mentioning the bot: ``@AbbyBot sync``."""

import logging
from typing import Literal

import discord
from discord.ext import commands

from abbybot_bot.bot import AbbyBot

log = logging.getLogger(__name__)


class Owner(commands.Cog):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot

    async def cog_check(self, ctx: commands.Context[AbbyBot]) -> bool:  # type: ignore[override]
        return await self.bot.is_owner(ctx.author)

    @commands.command(name="sync")
    async def sync(
        self,
        ctx: commands.Context[AbbyBot],
        scope: Literal["global", "here", "clear", "clear-global"] = "global",
    ) -> None:
        """Sync slash commands.

        - ``global``: register the current commands everywhere (takes a while to propagate).
        - ``here``: copy them to this guild only (instant; for testing).
        - ``clear``: remove this guild's copies.
        - ``clear-global``: remove every global command, including stale ones from old
          versions. Guild copies keep working; restart before syncing globally again.
        """
        if scope == "global":
            synced = await self.bot.tree.sync()
        elif scope == "clear-global":
            self.bot.tree.clear_commands(guild=None)
            synced = await self.bot.tree.sync()
        elif ctx.guild is None:
            await ctx.reply("`here` and `clear` only work inside a server.")
            return
        else:
            guild = discord.Object(id=ctx.guild.id)
            if scope == "here":
                self.bot.tree.copy_global_to(guild=guild)
            else:
                self.bot.tree.clear_commands(guild=guild)
            synced = await self.bot.tree.sync(guild=guild)
        log.info("Owner sync (%s): %d commands", scope, len(synced))
        await ctx.reply(f"Synced {len(synced)} command(s) ({scope}).")


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(Owner(bot))
