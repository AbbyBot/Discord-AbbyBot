"""Access to the bot's bundled files, wherever the package is installed."""

import io
from importlib.resources import files

import discord


def asset_exists(*parts: str) -> bool:
    return files("abbybot_bot.assets").joinpath(*parts).is_file()


def asset_bytes(*parts: str) -> bytes:
    return files("abbybot_bot.assets").joinpath(*parts).read_bytes()


def asset_file(*parts: str, filename: str | None = None) -> discord.File:
    """A bundled file ready to attach to a message."""
    return discord.File(io.BytesIO(asset_bytes(*parts)), filename=filename or parts[-1])
