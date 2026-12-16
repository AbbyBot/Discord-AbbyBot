"""General-purpose commands."""

import math
import random

from discord import app_commands
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.ui import AbbyInteraction, command_description, resolve_locale
from abbybot_core.i18n import t
from abbybot_core.services.latency import rate_latency


class General(commands.Cog):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot

    @app_commands.command(
        name="ping", description=command_description("Check AbbyBot's latency.", "ping")
    )
    async def ping(self, interaction: AbbyInteraction) -> None:
        locale = await resolve_locale(interaction)
        emoji = random.choice(self.bot.settings.emojis) if self.bot.settings.emojis else "🏓"
        await interaction.response.send_message(t("ping.pinging", locale, emoji=emoji))

        latency = 0 if math.isnan(self.bot.latency) else round(self.bot.latency * 1000)
        comment = t(f"ping.comment.{rate_latency(latency).value}", locale)
        await interaction.edit_original_response(
            content=t("ping.result", locale, latency=latency, comment=comment)
        )


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(General(bot))
