"""Reusable decorators for slash commands."""

from collections.abc import Callable
from typing import Any

import discord
from discord import app_commands

type Decorator = Callable[[Any], Any]


# ``extras`` of a subcommand that checks by itself who uses it: Discord only knows permissions of
# whole commands. /help and the website read it.
ADMINISTRATORS = {"permissions": discord.Permissions(administrator=True)}


def needed_permissions(command: app_commands.Command[Any, Any, Any]) -> discord.Permissions | None:
    """What a member needs to use a command, by default. ``None``: nothing."""
    own: discord.Permissions | None = command.extras.get("permissions")
    return own or (command.root_parent or command).default_permissions


def outside_data_cooldown() -> Decorator:
    """For commands that ask a third-party API: 3 uses per 15 seconds, per user and command."""
    return app_commands.checks.cooldown(3, 15.0)


def guild_only() -> Decorator:
    """The command only works inside a server (not in DMs)."""
    return app_commands.guild_only()
