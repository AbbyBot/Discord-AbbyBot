"""Reusable decorators for slash commands."""

from collections.abc import Callable
from typing import Any

from discord import app_commands

type Decorator = Callable[[Any], Any]


def guild_only() -> Decorator:
    """The command only works inside a server (not in DMs)."""
    return app_commands.guild_only()
