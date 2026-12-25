"""How Discord users look: avatar, decoration, nameplate, server tag and banner.

The browser builds the image addresses (see ``web/src/cdn.ts``); here are only the hashes.
Everything is optional: most users have none of it. Profile effects are not in Discord's API.
"""

from typing import Any

from pydantic import BaseModel


class NameplateOut(BaseModel):
    asset: str  # a folder on Discord's CDN
    palette: str


class ServerTagOut(BaseModel):
    guild_id: str
    text: str
    badge: str | None


class ProfileOut(BaseModel):
    id: str
    name: str
    username: str
    avatar: str | None = None
    banner: str | None = None
    accent_color: int | None = None
    decoration: str | None = None
    nameplate: NameplateOut | None = None
    tag: ServerTagOut | None = None


def profile_from_user(user: dict[str, Any]) -> ProfileOut:
    """Build a profile from a Discord user object."""
    nameplate = (user.get("collectibles") or {}).get("nameplate")
    tag = user.get("primary_guild") or {}
    shows_tag = tag.get("identity_enabled") and tag.get("tag") and tag.get("identity_guild_id")
    return ProfileOut(
        id=user["id"],
        name=user.get("global_name") or user["username"],
        username=user["username"],
        avatar=user.get("avatar"),
        banner=user.get("banner"),
        accent_color=user.get("accent_color"),
        decoration=(user.get("avatar_decoration_data") or {}).get("asset"),
        nameplate=(
            NameplateOut(asset=nameplate["asset"], palette=nameplate.get("palette", ""))
            if nameplate
            else None
        ),
        tag=(
            ServerTagOut(guild_id=tag["identity_guild_id"], text=tag["tag"], badge=tag.get("badge"))
            if shows_tag
            else None
        ),
    )


class BotOut(BaseModel):
    """AbbyBot as she looks in one server, for the message previews."""

    id: str
    name: str
    avatar: str | None
    guild_avatar: str | None
    decoration: str | None


def bot_from_member(member: dict[str, Any]) -> BotOut:
    profile = profile_from_user(member["user"])
    own_decoration = (member.get("avatar_decoration_data") or {}).get("asset")
    return BotOut(
        id=profile.id,
        name=member.get("nick") or profile.name,
        avatar=profile.avatar,
        guild_avatar=member.get("avatar"),
        decoration=own_decoration or profile.decoration,
    )
