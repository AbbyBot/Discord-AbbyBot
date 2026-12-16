"""Per-interaction context: which guild settings and language apply."""

from typing import TYPE_CHECKING

import discord

from abbybot_bot.ui.convert import guild_info, locale_from_discord
from abbybot_core.i18n import Locale
from abbybot_core.services import GuildSettings

if TYPE_CHECKING:
    from abbybot_bot.bot import AbbyBot

# Lazily evaluated, so the import above is only needed by type checkers.
type AbbyInteraction = discord.Interaction[AbbyBot]


async def guild_settings(interaction: AbbyInteraction) -> GuildSettings | None:
    """Settings of the interaction's guild, registering it on the fly if needed.

    ``None`` outside of a guild (DMs, or guilds AbbyBot is not a member of).
    """
    if interaction.guild is None:
        return None
    return await interaction.client.services.guilds.get_or_register(guild_info(interaction.guild))


async def resolve_locale(interaction: AbbyInteraction) -> Locale:
    """The guild's language; outside of a guild, the user's Discord client language."""
    settings = await guild_settings(interaction)
    return settings.locale if settings else locale_from_discord(interaction.locale)
