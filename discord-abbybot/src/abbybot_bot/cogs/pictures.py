"""Pictures from the internet: /animal and /react."""

import discord
from discord import app_commands
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.ui import AbbyInteraction, command_description, resolve_locale
from abbybot_bot.ui.checks import outside_data_cooldown
from abbybot_bot.ui.embeds import abby_embed
from abbybot_bot.ui.translator import translated_text
from abbybot_core.i18n import t
from abbybot_core.sources import pictures
from abbybot_core.sources.pictures import Animal, Picture, Reaction

ANIMAL_CHOICES = [
    app_commands.Choice(
        name=translated_text(animal.value.capitalize(), f"animal.kind.{animal.value}"),
        value=animal.value,
    )
    for animal in Animal
]
REACTION_CHOICES = [
    app_commands.Choice(
        name=translated_text(t(f"react.name.{reaction.value}"), f"react.name.{reaction.value}"),
        value=reaction.value,
    )
    for reaction in Reaction
]


def picture_embed(picture: Picture) -> discord.Embed:
    embed = abby_embed()
    embed.set_image(url=picture.url)
    embed.set_footer(text=picture.source)
    return embed


class Pictures(commands.Cog):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot
        self.pictures = pictures.Pictures(
            bot.external_api(*pictures.CATS),
            bot.external_api(*pictures.DOGS),
            bot.external_api(*pictures.GIFS),
        )

    @app_commands.command(
        name="animal",
        description=command_description("See a random photo of a cat or a dog.", "animal"),
    )
    @app_commands.describe(kind=translated_text("Which animal", "params.animal"))
    @app_commands.choices(kind=ANIMAL_CHOICES)
    @outside_data_cooldown()
    async def animal(self, interaction: AbbyInteraction, kind: app_commands.Choice[str]) -> None:
        await interaction.response.defer()
        picture = await self.pictures.animal(Animal(kind.value))
        await interaction.followup.send(embed=picture_embed(picture))

    @app_commands.command(
        name="react",
        description=command_description("React with an anime GIF, alone or to someone.", "react"),
    )
    @app_commands.describe(
        action=translated_text("What you do", "params.action"),
        user=translated_text("To whom (optional)", "params.to_whom"),
    )
    @app_commands.choices(action=REACTION_CHOICES)
    @outside_data_cooldown()
    async def react(
        self,
        interaction: AbbyInteraction,
        action: app_commands.Choice[str],
        user: discord.User | None = None,
    ) -> None:
        locale = await resolve_locale(interaction)
        if user is not None and user.id == interaction.user.id:
            user = None
        if user is not None and not await self.bot.services.users.participates(user.id):
            await interaction.response.send_message(
                t("react.not_participating", locale), ephemeral=True
            )
            return
        await interaction.response.defer()
        picture = await self.pictures.reaction(Reaction(action.value))
        author = discord.utils.escape_markdown(interaction.user.display_name)
        if user is None:
            text = t(f"react.alone.{action.value}", locale, user=author)
        else:
            text = t(f"react.to.{action.value}", locale, user=author, target=user.mention)
        await interaction.followup.send(
            text,
            embed=picture_embed(picture),
            allowed_mentions=discord.AllowedMentions(
                everyone=False, roles=False, users=[user] if user else False
            ),
        )


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(Pictures(bot))
