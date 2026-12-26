"""Reusable decorators for slash commands."""

from collections.abc import Callable
from typing import Any

from discord import app_commands

type Decorator = Callable[[Any], Any]


def outside_data_cooldown() -> Decorator:
    """For commands that ask a third-party API: 3 uses per 15 seconds, per user and command."""
    return app_commands.checks.cooldown(3, 15.0)


def guild_only() -> Decorator:
    """The command only works inside a server (not in DMs)."""
    return app_commands.guild_only()
