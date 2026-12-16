"""Discord-side building blocks shared by every cog."""

from abbybot_bot.ui.checks import admin_only, guild_only
from abbybot_bot.ui.context import AbbyInteraction, guild_settings, resolve_locale
from abbybot_bot.ui.embeds import BRAND_COLOR, abby_embed
from abbybot_bot.ui.translator import command_description

__all__ = [
    "BRAND_COLOR",
    "AbbyInteraction",
    "abby_embed",
    "admin_only",
    "command_description",
    "guild_only",
    "guild_settings",
    "resolve_locale",
]
