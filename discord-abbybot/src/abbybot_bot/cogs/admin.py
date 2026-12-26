"""Server settings that also have a command: /set_language. The rest are in the dashboard."""

from discord import app_commands
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.ui import AbbyInteraction, command_description
from abbybot_bot.ui.checks import guild_only
from abbybot_bot.ui.context import guild_settings
from abbybot_bot.ui.errors import RefusedError
from abbybot_bot.ui.translator import translated_text
from abbybot_core.i18n import Locale, t
from abbybot_core.services import Actor

LANGUAGE_CHOICES = [
    app_commands.Choice(name=locale.native_name, value=locale.value) for locale in Locale
]


class Admin(commands.Cog):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot

    @app_commands.command(
        name="set_language",
        description=command_description(
            "Change AbbyBot's language in this server.", "set_language"
        ),
    )
    @guild_only()
    @app_commands.default_permissions(administrator=True)
    @app_commands.describe(language=translated_text("The new language", "params.language"))
    @app_commands.choices(language=LANGUAGE_CHOICES)
    async def set_language(
        self, interaction: AbbyInteraction, language: app_commands.Choice[str]
    ) -> None:
        # Discord hides the command from everyone else, but a server can hand it to other roles in
        # Server Settings > Integrations. The rule is the dashboard's: owner or administrator.
        if not interaction.permissions.administrator:
            raise RefusedError("errors.administrators_only")
        current = await guild_settings(interaction)  # registers the server if needed
        if current is None:
            raise app_commands.NoPrivateMessage
        settings = await self.bot.services.guilds.update(
            current.guild_id,
            locale=Locale(language.value),
            actor=Actor(interaction.user.id, interaction.user.name),
        )
        # Answer in the new language, which also shows the change worked.
        await interaction.response.send_message(t("admin.language_set", settings.locale))


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(Admin(bot))
