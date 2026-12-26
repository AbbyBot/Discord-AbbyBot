"""Who is behind something AbbyBot does for a moderator.

Discord's audit log only sees AbbyBot, so the reason she gives starts with the moderator:
``marie (123456789012345678): spam``. The logs read it back.
"""

import re
from typing import Any

import discord

_SIGNED = re.compile(r"(?P<name>\S{1,40}) \((?P<id>\d{15,20})\)(?:: (?P<reason>.*))?", re.DOTALL)
AUDIT_REASON_LIMIT = 512


def signed_reason(moderator: discord.abc.User, reason: str | None) -> str:
    signature = f"{moderator.name} ({moderator.id})"
    return (f"{signature}: {reason}" if reason else signature)[:AUDIT_REASON_LIMIT]


def read_reason(author: Any, reason: str | None, bot_id: int | None) -> tuple[Any, str | None]:
    """The person responsible and their reason, for an entry of the audit log."""
    # Only AbbyBot's own entries: anyone can write a reason that looks like a signature.
    if author is None or author.id != bot_id or reason is None:
        return author, reason
    signed = _SIGNED.fullmatch(reason)
    if signed is None:
        return author, reason
    moderator = discord.Object(int(signed["id"]))
    moderator.name = signed["name"]  # type: ignore[attr-defined]
    return moderator, signed["reason"]
