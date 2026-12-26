"""Owner-only maintenance commands, invoked by mentioning the bot: ``@AbbyBot sync``."""

import logging
from typing import Literal

from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.commands_sync import publish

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
        scope: Literal["global", "clear"] = "global",
    ) -> None:
        """Slash commands are published at startup when they change. This is for repairs.

        - ``global``: publish them everywhere now, replacing the ones Discord has.
        - ``clear``: remove the copies that only exist in this server, which show up twice.
        """
        if scope == "global":
            count = await publish(self.bot.tree, self.bot.redis)
            await ctx.reply(f"Published {count} commands to every server.")
        elif ctx.guild is None:
            await ctx.reply("`clear` only works inside a server.")
        else:
            self.bot.tree.clear_commands(guild=ctx.guild)
            await self.bot.tree.sync(guild=ctx.guild)
            await ctx.reply("Removed this server's own copies of the commands.")
        log.info("Owner sync: %s", scope)


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(Owner(bot))
