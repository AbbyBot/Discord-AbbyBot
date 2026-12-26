"""/language: the language AbbyBot speaks in a server. It can also be changed in the dashboard."""

from discord import app_commands
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.ui import AbbyInteraction, abby_embed, command_description
from abbybot_bot.ui.checks import ADMINISTRATORS
from abbybot_bot.ui.context import guild_settings
from abbybot_bot.ui.errors import RefusedError
from abbybot_bot.ui.translator import translated_text
from abbybot_core.i18n import Locale, t
from abbybot_core.services import Actor, GuildSettings

LANGUAGE_CHOICES = [
    app_commands.Choice(name=locale.native_name, value=locale.value) for locale in Locale
]


async def _settings(interaction: AbbyInteraction) -> GuildSettings:
    settings = await guild_settings(interaction)  # registers the server if needed
    if settings is None:
        raise app_commands.NoPrivateMessage
    return settings


@app_commands.guild_only()
class Language(
    commands.GroupCog,
    group_name="language",
    group_description=command_description("AbbyBot's language in this server.", "language"),
):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot
        super().__init__()

    @app_commands.command(
        name="info",
        description=command_description(
            "See which language AbbyBot speaks in this server.", "language_info"
        ),
    )
    async def info(self, interaction: AbbyInteraction) -> None:
        locale = (await _settings(interaction)).locale
        embed = abby_embed(t("language.title", locale), t("language.how_to_change", locale))
        embed.add_field(name=t("language.current", locale), value=locale.native_name)
        embed.add_field(
            name=t("language.available", locale),
            value=", ".join(option.native_name for option in Locale),
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # Discord has no permissions for a part of a command, so everyone sees this one.
    @app_commands.command(
        name="set",
        description=command_description(
            "Change AbbyBot's language in this server.", "language_set"
        ),
        extras=ADMINISTRATORS,
    )
    @app_commands.describe(language=translated_text("The new language", "params.language"))
    @app_commands.choices(language=LANGUAGE_CHOICES)
    async def set(self, interaction: AbbyInteraction, language: app_commands.Choice[str]) -> None:
        # The dashboard's rule: the owner and the administrators.
        if not interaction.permissions.administrator:
            raise RefusedError("errors.administrators_only")
        current = await _settings(interaction)
        settings = await self.bot.services.guilds.update(
            current.guild_id,
            locale=Locale(language.value),
            actor=Actor(interaction.user.id, interaction.user.name),
        )
        # Answer in the new language, which also shows the change worked.
        await interaction.response.send_message(t("language.changed", settings.locale))


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(Language(bot))
