"""Global slash command error handling: every failure gets a translated, ephemeral reply."""

import logging
import math
from dataclasses import dataclass, field
from typing import Any

from discord import app_commands

from abbybot_bot.ui.context import AbbyInteraction, resolve_locale
from abbybot_bot.ui.convert import locale_from_discord
from abbybot_core.error_reports import describe_error
from abbybot_core.errors import (
    ExternalNotFoundError,
    ExternalUnavailableError,
    ImageTooLargeError,
    RateLimitedError,
    UnsupportedImageError,
    UserOptedOutError,
)
from abbybot_core.i18n import Locale, t

log = logging.getLogger(__name__)


class NotParticipatingError(app_commands.CheckFailure):
    """The user opted out of AbbyBot, so commands do nothing for them."""


class RefusedError(app_commands.AppCommandError):
    """The command cannot do that. ``key`` is the message that explains why."""

    def __init__(self, key: str, **params: Any) -> None:
        super().__init__(key)
        self.key = key
        self.params = params


@dataclass(frozen=True, slots=True)
class ErrorReply:
    key: str
    params: dict[str, Any] = field(default_factory=dict)
    expected: bool = True  # expected errors are user mistakes, not bugs: no traceback logged


def classify(error: Exception) -> ErrorReply:
    """Which message a command error should produce (pure, so it is easy to test)."""
    if isinstance(error, app_commands.CommandInvokeError):
        error = error.original  # an exception raised by the command itself
    if isinstance(error, RefusedError):
        return ErrorReply(error.key, error.params)
    if isinstance(error, UserOptedOutError | NotParticipatingError):
        return ErrorReply("errors.opted_out")
    if isinstance(error, ImageTooLargeError):
        return ErrorReply("image.too_large", {"max_mb": error.limit // (1024 * 1024)})
    if isinstance(error, UnsupportedImageError):
        return ErrorReply("image.unsupported")
    if isinstance(error, RateLimitedError):
        return ErrorReply("errors.cooldown", {"seconds": math.ceil(error.retry_after)})
    if isinstance(error, ExternalNotFoundError):
        return ErrorReply("errors.not_found")
    if isinstance(error, ExternalUnavailableError):
        return ErrorReply("errors.service_unavailable", {"service": error.service})
    if isinstance(error, app_commands.CommandNotFound):
        return ErrorReply("errors.command_not_found")
    if isinstance(error, app_commands.NoPrivateMessage):
        return ErrorReply("errors.guild_only")
    if isinstance(error, app_commands.CommandOnCooldown):
        return ErrorReply("errors.cooldown", {"seconds": math.ceil(error.retry_after)})
    return ErrorReply("errors.unexpected", expected=False)


async def _locale_for_error(interaction: AbbyInteraction) -> Locale:
    try:
        return await resolve_locale(interaction)
    except Exception:  # the error may come from the database itself
        return locale_from_discord(interaction.locale)


async def handle_command_error(interaction: AbbyInteraction, error: Exception) -> None:
    """Reply to a failed command, modal or button with a translated, ephemeral message."""
    reply = classify(error)
    params = dict(reply.params)
    if isinstance(error, app_commands.CommandNotFound):
        command = " ".join([*error.parents, error.name])
        # Discord still lists a command this code no longer has (an old registration).
        log.warning(
            "Unknown command /%s used in guild %s: stale registration? "
            "Run '@AbbyBot sync' (or 'sync clear' in that guild) to remove it.",
            command,
            interaction.guild_id,
        )
    else:
        command = interaction.command.qualified_name if interaction.command else "?"
        if reply.expected:
            log.info("/%s rejected for user %s: %s", command, interaction.user.id, error)
        else:
            cause = error.original if isinstance(error, app_commands.CommandInvokeError) else error
            report = describe_error(
                cause,
                source="bot",
                place=f"/{command}" if interaction.command else "button or form",
                guild_id=interaction.guild_id,
            )
            params["code"] = report.code  # to find it in the internal panel
            log.error(
                "Unhandled error in /%s [%s]",
                command,
                report.code,
                exc_info=error,
                extra={"report": report},
            )

    text = t(reply.key, await _locale_for_error(interaction), **params)
    try:
        if interaction.response.is_done():
            await interaction.followup.send(text, ephemeral=True)
        else:
            await interaction.response.send_message(text, ephemeral=True)
    except Exception:
        log.warning("Could not send the error reply for /%s", command, exc_info=True)
