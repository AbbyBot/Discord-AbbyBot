"""Server administration: /set_language and /events_control."""

from discord import app_commands
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.ui import AbbyInteraction, admin_only, command_description
from abbybot_bot.ui.convert import guild_info
from abbybot_bot.ui.translator import translated_text
from abbybot_core.i18n import Locale, t

LANGUAGE_CHOICES = [
    app_commands.Choice(name=locale.native_name, value=locale.value) for locale in Locale
]
EVENTS_CHOICES = [
    app_commands.Choice(name=translated_text("Enable", "admin.choice.enable"), value=1),
    app_commands.Choice(name=translated_text("Disable", "admin.choice.disable"), value=0),
]


class Admin(commands.Cog):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot

    async def _ensure_guild(self, interaction: AbbyInteraction) -> int:
        assert interaction.guild is not None  # guaranteed by admin_only (guild only)
        await self.bot.services.guilds.get_or_register(guild_info(interaction.guild))
        return interaction.guild.id

    @app_commands.command(
        name="set_language",
        description=command_description(
            "Change AbbyBot's language for this server (administrators only).", "set_language"
        ),
    )
    @admin_only()
    @app_commands.choices(language=LANGUAGE_CHOICES)
    async def set_language(
        self, interaction: AbbyInteraction, language: app_commands.Choice[str]
    ) -> None:
        guild_id = await self._ensure_guild(interaction)
        settings = await self.bot.services.guilds.set_locale(guild_id, Locale(language.value))
        # Answer in the new language, which also shows the change worked.
        await interaction.response.send_message(t("admin.language_set", settings.locale))

    @app_commands.command(
        name="events_control",
        description=command_description(
            "Enable or disable AbbyBot's automatic reactions (administrators only).",
            "events_control",
        ),
    )
    @admin_only()
    @app_commands.choices(state=EVENTS_CHOICES)
    async def events_control(
        self, interaction: AbbyInteraction, state: app_commands.Choice[int]
    ) -> None:
        guild_id = await self._ensure_guild(interaction)
        enabled = bool(state.value)
        settings = await self.bot.services.guilds.set_events_enabled(guild_id, enabled)
        key = "admin.events_enabled" if enabled else "admin.events_disabled"
        await interaction.response.send_message(t(key, settings.locale))


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(Admin(bot))
