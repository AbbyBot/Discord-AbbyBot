"""Sending messages on AbbyBot's own initiative (not as a reply to a command)."""

import logging
from typing import Any

import discord

from abbybot_core.deliveries import Delivery

log = logging.getLogger(__name__)

type GuildMessageable = discord.TextChannel | discord.VoiceChannel | discord.StageChannel


def configured_channel(guild: discord.Guild, channel_id: int | None) -> GuildMessageable | None:
    """The channel an admin picked, or ``None`` if it was deleted or cannot hold messages."""
    channel = guild.get_channel(channel_id) if channel_id is not None else None
    if channel is None or not hasattr(channel, "send"):
        return None
    return channel  # type: ignore[return-value]


async def send_safely(target: discord.abc.Messageable, **message: Any) -> Delivery:
    """Send a message; a missing permission or a Discord failure is logged, never raised."""
    try:
        await target.send(**message)
    except discord.Forbidden:
        log.info("Not allowed to write to %s", getattr(target, "id", "?"))
        return Delivery.FORBIDDEN
    except discord.HTTPException:
        log.warning("Could not write to %s", getattr(target, "id", "?"), exc_info=True)
        return Delivery.FAILED
    return Delivery.SENT
