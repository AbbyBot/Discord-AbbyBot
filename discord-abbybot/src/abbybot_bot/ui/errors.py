"""Global slash command error handling: every failure gets a translated, ephemeral reply."""

import logging
import math
from dataclasses import dataclass, field
from typing import Any

from discord import app_commands

from abbybot_bot.ui.context import AbbyInteraction, resolve_locale
from abbybot_bot.ui.convert import locale_from_discord
from abbybot_core.i18n import Locale, t

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ErrorReply:
    key: str
    params: dict[str, Any] = field(default_factory=dict)
    expected: bool = True  # expected errors are user mistakes, not bugs: no traceback logged


def classify(error: app_commands.AppCommandError) -> ErrorReply:
    """Which message a command error should produce (pure, so it is easy to test)."""
    if isinstance(error, app_commands.NoPrivateMessage):
        return ErrorReply("errors.guild_only")
    if isinstance(error, app_commands.MissingPermissions):
        return ErrorReply("errors.admin_only")
    if isinstance(error, app_commands.CommandOnCooldown):
        return ErrorReply("errors.cooldown", {"seconds": math.ceil(error.retry_after)})
    return ErrorReply("errors.unexpected", expected=False)


async def _locale_for_error(interaction: AbbyInteraction) -> Locale:
    try:
        return await resolve_locale(interaction)
    except Exception:  # the error may come from the database itself
        return locale_from_discord(interaction.locale)


async def handle_command_error(
    interaction: AbbyInteraction, error: app_commands.AppCommandError
) -> None:
    reply = classify(error)
    command = interaction.command.qualified_name if interaction.command else "?"
    if reply.expected:
        log.info("/%s rejected for user %s: %s", command, interaction.user.id, error)
    else:
        log.error("Unhandled error in /%s", command, exc_info=error)

    text = t(reply.key, await _locale_for_error(interaction), **reply.params)
    try:
        if interaction.response.is_done():
            await interaction.followup.send(text, ephemeral=True)
        else:
            await interaction.response.send_message(text, ephemeral=True)
    except Exception:
        log.warning("Could not send the error reply for /%s", command, exc_info=True)
