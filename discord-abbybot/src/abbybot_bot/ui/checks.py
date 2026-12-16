"""Reusable decorators for slash commands.

Both combine a Discord-side default (the command is hidden where it cannot be used) with a
runtime check, because server admins can override command visibility. Failures are turned into
translated replies by the global error handler (``ui/errors.py``).
"""

from collections.abc import Callable
from typing import Any

from discord import app_commands

type Decorator = Callable[[Any], Any]


def guild_only() -> Decorator:
    """The command only works inside a server (not in DMs)."""
    return app_commands.guild_only()


def admin_only() -> Decorator:
    """The command needs the Administrator permission (also implies ``guild_only``)."""

    def decorator(func: Any) -> Any:
        func = app_commands.checks.has_permissions(administrator=True)(func)
        func = app_commands.default_permissions(administrator=True)(func)
        return app_commands.guild_only()(func)

    return decorator
