"""Fun commands: /rockpaperscissors."""

import asyncio

from discord import app_commands
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.ui import AbbyInteraction, command_description, resolve_locale
from abbybot_bot.ui.translator import translated_text
from abbybot_core.i18n import Locale, t
from abbybot_core.services.games import Hand, random_hand, resolve

HAND_CHOICES = [
    app_commands.Choice(
        name=translated_text(hand.value.capitalize(), f"rps.choice.{hand.value}"), value=hand.value
    )
    for hand in Hand
]
# Pauses that give the game some suspense, in seconds.
SUSPENSE = (1.0, 1.5)


def hand_name(hand: Hand, locale: Locale) -> str:
    return t(f"rps.choice.{hand.value}", locale)


class Fun(commands.Cog):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot

    @app_commands.command(
        name="rockpaperscissors",
        description=command_description(
            "Play rock, paper, scissors against AbbyBot.", "rockpaperscissors"
        ),
    )
    @app_commands.choices(choice=HAND_CHOICES)
    async def rockpaperscissors(
        self, interaction: AbbyInteraction, choice: app_commands.Choice[str]
    ) -> None:
        locale = await resolve_locale(interaction)
        player, abby = Hand(choice.value), random_hand()
        player_name, abby_name = hand_name(player, locale), hand_name(abby, locale)

        lines = [t("rps.you_chose", locale, choice=player_name)]
        await interaction.response.send_message("\n".join(lines))
        for pause, line in zip(
            SUSPENSE,
            (t("rps.thinking", locale), t("rps.bot_choice", locale, choice=abby_name)),
            strict=True,
        ):
            await asyncio.sleep(pause)
            lines.append(line)
            await interaction.edit_original_response(content="\n".join(lines))

        outcome = resolve(player, abby)
        lines.append(
            t(f"rps.{outcome.value}", locale, user_choice=player_name, bot_choice=abby_name)
        )
        await interaction.edit_original_response(content="\n".join(lines))


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(Fun(bot))
