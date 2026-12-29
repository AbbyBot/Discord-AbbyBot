"""Discord permission math, for what AbbyBot can do in a guild."""

from collections.abc import Iterable
from typing import Any
from urllib.parse import urlencode

KICK_MEMBERS = 1 << 1
BAN_MEMBERS = 1 << 2
ADMINISTRATOR = 1 << 3
VIEW_AUDIT_LOG = 1 << 7
VIEW_CHANNEL = 1 << 10
SEND_MESSAGES = 1 << 11
MANAGE_MESSAGES = 1 << 13
EMBED_LINKS = 1 << 14
ATTACH_FILES = 1 << 15
READ_MESSAGE_HISTORY = 1 << 16
USE_EXTERNAL_EMOJIS = 1 << 18
CONNECT = 1 << 20
SPEAK = 1 << 21
MANAGE_ROLES = 1 << 28
MODERATE_MEMBERS = 1 << 40

# What AbbyBot needs besides writing messages. The dashboard says which ones are missing.
NEEDED = {
    "view_audit_log": VIEW_AUDIT_LOG,
    "manage_roles": MANAGE_ROLES,
    "moderate_members": MODERATE_MEMBERS,
    "kick_members": KICK_MEMBERS,
    "ban_members": BAN_MEMBERS,
    "manage_messages": MANAGE_MESSAGES,
}

ALL = ~0
POST_EMBEDS = VIEW_CHANNEL | SEND_MESSAGES | EMBED_LINKS
# Requested when adding AbbyBot to a server.
INVITE_PERMISSIONS = (
    POST_EMBEDS
    | ATTACH_FILES
    | READ_MESSAGE_HISTORY
    | USE_EXTERNAL_EMOJIS
    | CONNECT  # radio
    | SPEAK
    | sum(NEEDED.values())
)


def invite_url(application_id: int | str) -> str:
    """Where a server administrator adds AbbyBot."""
    query = {
        "client_id": application_id,
        "scope": "bot applications.commands",
        "permissions": INVITE_PERMISSIONS,
    }
    return f"https://discord.com/oauth2/authorize?{urlencode(query)}"


def can_configure(user_guild: dict[str, Any]) -> bool:
    """Whether the logged-in user owns or administers a guild (from ``/users/@me/guilds``)."""
    return bool(user_guild.get("owner")) or bool(int(user_guild["permissions"]) & ADMINISTRATOR)


def guild_permissions(guild_id: int, role_ids: Iterable[str], roles: list[dict[str, Any]]) -> int:
    """Combined permissions of a member. The @everyone role shares the guild's ID."""
    owned = {str(guild_id), *role_ids}
    total = 0
    for role in roles:
        if role["id"] in owned:
            total |= int(role["permissions"])
    return ALL if total & ADMINISTRATOR else total


def channel_permissions(
    base: int, guild_id: int, member_id: str, role_ids: Iterable[str], channel: dict[str, Any]
) -> int:
    """Apply a channel's overwrites, in Discord's order: @everyone, roles, member."""
    if base == ALL:
        return ALL
    overwrites = {o["id"]: o for o in channel.get("permission_overwrites") or []}
    everyone = str(guild_id)
    for group in ([everyone], [r for r in role_ids if r != everyone], [member_id]):
        matching = [overwrites[id_] for id_ in group if id_ in overwrites]
        deny = allow = 0
        for overwrite in matching:
            deny |= int(overwrite["deny"])
            allow |= int(overwrite["allow"])
        base = (base & ~deny) | allow
    return base
