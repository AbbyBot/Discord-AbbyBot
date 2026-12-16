"""Fun commands: /rockpaperscissors and /tell_history."""

import asyncio

from discord import app_commands
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.ui import AbbyInteraction, abby_embed, command_description, resolve_locale
from abbybot_bot.ui.translator import translated_text
from abbybot_core.db.models import DialogueTopic
from abbybot_core.i18n import Locale, t
from abbybot_core.services.games import Hand, random_hand, resolve

HAND_CHOICES = [
    app_commands.Choice(
        name=translated_text(hand.value.capitalize(), f"rps.choice.{hand.value}"), value=hand.value
    )
    for hand in Hand
]
TOPIC_NAMES = {
    DialogueTopic.ABOUT_HER: "About Her",
    DialogueTopic.LORE: "Lore",
    DialogueTopic.ADVICE: "Advice",
}
TOPIC_CHOICES = [
    app_commands.Choice(
        name=translated_text(TOPIC_NAMES[topic], f"dialogues.category.{topic.value}"),
        value=topic.value,
    )
    for topic in DialogueTopic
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
            "Play rock, paper, scissors against Abby.", "rockpaperscissors"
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

    @app_commands.command(
        name="tell_history",
        description=command_description(
            "Let Abby tell you something about herself, her world, or some advice.",
            "tell_history",
        ),
    )
    @app_commands.choices(category=TOPIC_CHOICES)
    async def tell_history(
        self, interaction: AbbyInteraction, category: app_commands.Choice[str]
    ) -> None:
        locale = await resolve_locale(interaction)
        topic = DialogueTopic(category.value)
        topic_name = t(f"dialogues.category.{topic.value}", locale)
        dialogue = await self.bot.services.dialogues.random_dialogue(topic, locale)
        if dialogue is None:
            await interaction.response.send_message(
                t("dialogues.empty", locale, category=topic_name), ephemeral=True
            )
            return
        await interaction.response.send_message(embed=abby_embed(topic_name, dialogue))


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(Fun(bot))
