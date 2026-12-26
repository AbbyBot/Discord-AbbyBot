"""Publishes slash commands globally: one publication serves every server, present and future."""

import hashlib
import json
import logging
from typing import Any

import discord
from discord import app_commands
from redis.asyncio import Redis

log = logging.getLogger(__name__)

# Discord limits publications, so unchanged commands are not sent on every restart. They are sent
# again after this time anyway, in case Discord's copy was changed by something else.
REMEMBER_FOR = 24 * 3600


def _key(application_id: int | None) -> str:
    return f"abbybot:published-commands:{application_id}"


async def fingerprint(tree: app_commands.CommandTree[Any]) -> str:
    """Changes whenever anything Discord shows about the commands does."""
    translator = tree.translator
    payload = [
        await command.get_translated_payload(tree, translator)
        if translator is not None
        else command.to_dict(tree)
        for command in tree.get_commands()
    ]
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


async def publish(tree: app_commands.CommandTree[Any], redis: Redis) -> int:
    """Send the commands to Discord, replacing the ones it has. Returns how many."""
    synced = await tree.sync()
    try:
        await redis.set(_key(tree.client.application_id), await fingerprint(tree), ex=REMEMBER_FOR)
    except Exception as error:
        log.debug("Could not remember the published commands: %r", error)
    return len(synced)


async def publish_if_changed(tree: app_commands.CommandTree[Any], redis: Redis) -> None:
    """For startup. A failure is logged, never fatal: the next start tries again."""
    try:
        known = await redis.get(_key(tree.client.application_id))
    except Exception:
        known = None  # publishing again is harmless
    if known is not None:
        known = known.decode() if isinstance(known, bytes) else known
        if known == await fingerprint(tree):
            log.info("Slash commands are up to date")
            return
    try:
        log.info("Published %d slash commands to every server", await publish(tree, redis))
    except (discord.HTTPException, app_commands.AppCommandError):
        log.exception("Could not publish the slash commands")
