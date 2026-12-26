"""Conversions from Discord objects to the plain values core services expect."""

import discord

from abbybot_core.i18n import Locale
from abbybot_core.repositories import GuildInfo, MemberInfo


def guild_info(guild: discord.Guild) -> GuildInfo:
    return GuildInfo(
        id=guild.id,
        name=guild.name,
        # `guild.owner` needs the owner to be cached; `owner_id` is always there.
        owner_id=guild.owner_id or 0,
        member_count=guild.member_count or 0,
    )


def member_info(member: discord.Member) -> MemberInfo:
    return MemberInfo(
        user_id=member.id,
        username=member.name,
        display_name=member.display_name,
        joined_at=member.joined_at,
    )


def locale_from_discord(locale: discord.Locale | None) -> Locale:
    """Map a Discord client locale ("es-ES", "es-419", "en-US"...) to one AbbyBot speaks."""
    if locale is None:
        return Locale.parse(None)
    return Locale.parse(locale.value.split("-")[0])
