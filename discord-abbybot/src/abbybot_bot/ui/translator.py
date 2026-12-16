"""Localizes slash command names/descriptions in the Discord UI.

Commands declare their description as ``locale_str("English text", key="commands.<name>")``.
Discord then shows each user the description in their client language when AbbyBot has it.
"""

from discord import Locale as DiscordLocale
from discord import app_commands

from abbybot_bot.ui.convert import locale_from_discord
from abbybot_core.i18n import DEFAULT_LOCALE, messages


def command_description(text: str, name: str) -> app_commands.locale_str:
    """Description for the command ``name``, translated via the ``commands.<name>`` key."""
    return app_commands.locale_str(text, key=f"commands.{name}")


class AbbyTranslator(app_commands.Translator):
    async def translate(
        self,
        string: app_commands.locale_str,
        locale: DiscordLocale,
        context: app_commands.TranslationContextTypes,
    ) -> str | None:
        key = string.extras.get("key")
        target = locale_from_discord(locale)
        if not key or target is DEFAULT_LOCALE:
            return None  # Discord uses the default (English) text
        return messages(target).get(key)
