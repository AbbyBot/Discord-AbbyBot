"""Server logs: moderation, members, messages, server changes and voice.

Each category has its own channel and event selection, configured in the dashboard.

Privacy: members who opted out (/privacy) only appear in the moderation log. Message logs never
include the text of a message (AbbyBot does not request the Message Content intent).

Moderation and server changes come from Discord's audit log, which says who did it and why. That
needs the *View Audit Log* permission; the dashboard warns when it is missing.
"""

import datetime as dt
import logging
from typing import Any

import discord
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.ui.audit import read_reason
from abbybot_bot.ui.bursts import EmbedOutbox
from abbybot_bot.ui.channels import configured_channel
from abbybot_bot.ui.convert import guild_info
from abbybot_core.deliveries import Delivery
from abbybot_core.guild_config import LogCategory, LogEvent
from abbybot_core.i18n import t
from abbybot_core.services import WarningEntry

log = logging.getLogger(__name__)

FIELD_LIMIT = 1024
# An edit older than this is not an edit: Discord also sends updates when a link preview loads.
EDIT_FRESHNESS = dt.timedelta(minutes=1)

COLOURS = {
    LogCategory.MODERATION: discord.Colour.from_rgb(196, 57, 49),
    LogCategory.MEMBERS: discord.Colour.from_rgb(79, 138, 91),
    LogCategory.MESSAGES: discord.Colour.from_rgb(201, 145, 52),
    LogCategory.SERVER: discord.Colour.from_rgb(82, 116, 166),
    LogCategory.VOICE: discord.Colour.from_rgb(125, 97, 158),
}

Action = discord.AuditLogAction
MODERATION_ACTIONS = {
    Action.ban: LogEvent.BAN,
    Action.unban: LogEvent.UNBAN,
    Action.kick: LogEvent.KICK,
}
# Audit log action -> (event, title). Titles live in ``logs.title.*``.
SERVER_ACTIONS = {
    Action.channel_create: (LogEvent.SERVER_CHANNELS, "channel_create"),
    Action.channel_update: (LogEvent.SERVER_CHANNELS, "channel_update"),
    Action.channel_delete: (LogEvent.SERVER_CHANNELS, "channel_delete"),
    Action.overwrite_create: (LogEvent.SERVER_CHANNELS, "channel_permissions"),
    Action.overwrite_update: (LogEvent.SERVER_CHANNELS, "channel_permissions"),
    Action.overwrite_delete: (LogEvent.SERVER_CHANNELS, "channel_permissions"),
    Action.role_create: (LogEvent.SERVER_ROLES, "role_create"),
    Action.role_update: (LogEvent.SERVER_ROLES, "role_update"),
    Action.role_delete: (LogEvent.SERVER_ROLES, "role_delete"),
    Action.emoji_create: (LogEvent.SERVER_EMOJIS, "emoji_create"),
    Action.emoji_update: (LogEvent.SERVER_EMOJIS, "emoji_update"),
    Action.emoji_delete: (LogEvent.SERVER_EMOJIS, "emoji_delete"),
    Action.sticker_create: (LogEvent.SERVER_EMOJIS, "sticker_create"),
    Action.sticker_update: (LogEvent.SERVER_EMOJIS, "sticker_update"),
    Action.sticker_delete: (LogEvent.SERVER_EMOJIS, "sticker_delete"),
    Action.invite_create: (LogEvent.SERVER_INVITES, "invite_create"),
    Action.invite_delete: (LogEvent.SERVER_INVITES, "invite_delete"),
    Action.guild_update: (LogEvent.SERVER_SETTINGS, "server_update"),
}

# Field name (``logs.field.*``) -> already formatted value. Empty values are not shown.
type Fields = dict[str, str | None]


def format_user(user: Any) -> str | None:
    """Mention plus name: mentions of users who left do not resolve on every client."""
    if user is None:
        return None
    name = getattr(user, "name", None)
    return f"<@{user.id}> (`{name or user.id}`)"


def format_time(moment: dt.datetime) -> str:
    return discord.utils.format_dt(moment, "f")


def format_roles(roles: list[discord.Role]) -> str:
    return ", ".join(role.mention for role in roles)


def format_changes(entry: discord.AuditLogEntry) -> str | None:
    """``name: "old" → "new"`` for plain values; just the attribute for complex ones."""
    before, after = dict(entry.before), dict(entry.after)
    lines = []
    for name in sorted(before.keys() | after.keys()):
        old, new = before.get(name), after.get(name)
        if all(isinstance(value, str | int | float | None) for value in (old, new)):
            lines.append(f"`{name}`: {_plain(old)} → {_plain(new)}")
        else:
            lines.append(f"`{name}`")
    return "\n".join(lines) or None


def _plain(value: str | float | None) -> str:
    if value is None or value == "":
        return "—"
    text = str(value)
    return discord.utils.escape_markdown(text if len(text) <= 100 else text[:99] + "…")


def target_name(entry: discord.AuditLogEntry) -> str | None:
    """What changed. Deleted things are only known by the name in the audit log entry."""
    for source in (entry.before, entry.after):
        code = getattr(source, "code", None)
        if code:
            return f"`{code}`"
    target: Any = entry.target
    if isinstance(target, discord.abc.GuildChannel | discord.Role):
        return f"{target.mention} (`{target.name}`)"
    name = (
        getattr(target, "name", None)
        or getattr(entry.before, "name", None)
        or getattr(entry.after, "name", None)
    )
    return f"`{name}`" if name else None


class Logs(commands.Cog):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot
        self.outbox = EmbedOutbox(self._report)

    async def _report(self, source: Any, result: Delivery) -> None:
        guild_id, module = source
        await self.bot.deliveries.record(guild_id, module, result)

    async def cog_unload(self) -> None:
        await self.outbox.close()

    async def _participates(self, user: Any) -> bool:
        return user is not None and await self.bot.services.users.participates(user.id)

    async def _log(
        self,
        guild: discord.Guild,
        event: LogEvent,
        fields: Fields,
        *,
        title: str | None = None,
        subject: Any = None,
        channel: Any = None,
    ) -> None:
        """Post an event if the guild wants it.

        ``subject`` is the user it is about: users who opted out are only logged for moderation.
        ``channel`` is where it happened, to honour the ignored channels.
        """
        settings = await self.bot.services.guilds.get_or_register(guild_info(guild))
        config = settings.config.log(event.category)
        if not config.wants(event):
            return
        if channel is not None:
            places = {
                channel.id,
                getattr(channel, "category_id", None),
                getattr(channel, "parent_id", None),
            }
            if places & set(config.ignored_channel_ids):
                return
        if (
            subject is not None
            and event.category is not LogCategory.MODERATION
            and not await self._participates(subject)
        ):
            return
        module = f"log_{event.category.value}"
        target = configured_channel(guild, config.channel_id)
        if target is None:
            await self.bot.deliveries.record(guild.id, module, Delivery.CHANNEL_MISSING)
            return

        locale = settings.locale
        embed = discord.Embed(
            title=t(f"logs.title.{title or event.value.replace('.', '_')}", locale),
            colour=COLOURS[event.category],
            timestamp=discord.utils.utcnow(),
        )
        for name, value in fields.items():
            if value:
                embed.add_field(
                    name=t(f"logs.field.{name}", locale), value=value[:FIELD_LIMIT], inline=False
                )
        await self.outbox.send(target, embed, locale, (guild.id, module))

    # --- moderation and server changes ---------------------------------------------------------

    @commands.Cog.listener()
    async def on_audit_log_entry_create(self, entry: discord.AuditLogEntry) -> None:
        if entry.action in MODERATION_ACTIONS:
            await self._log_moderation(entry, MODERATION_ACTIONS[entry.action])
        elif entry.action is Action.member_update and hasattr(entry.after, "timed_out_until"):
            until: dt.datetime | None = entry.after.timed_out_until
            if until is not None and until > discord.utils.utcnow():
                await self._log_moderation(entry, LogEvent.TIMEOUT, until=until)
            else:
                await self._log_moderation(
                    entry, LogEvent.TIMEOUT, title="moderation_timeout_removed"
                )
        elif entry.action in SERVER_ACTIONS:
            await self._log_server_change(entry)

    async def _log_moderation(
        self,
        entry: discord.AuditLogEntry,
        event: LogEvent,
        *,
        title: str | None = None,
        until: dt.datetime | None = None,
    ) -> None:
        me = self.bot.user
        moderator, reason = read_reason(entry.user, entry.reason, me.id if me else None)
        fields: Fields = {
            "user": format_user(entry.target),
            "moderator": format_user(moderator),
            "until": format_time(until) if until else None,
            "reason": discord.utils.escape_markdown(reason) if reason else None,
        }
        await self._log(entry.guild, event, fields, title=title)

    # Warnings only exist in AbbyBot: the moderation cog dispatches these two.

    @commands.Cog.listener()
    async def on_member_warned(
        self, member: discord.Member, moderator: discord.Member, reason: str | None, count: int
    ) -> None:
        fields: Fields = {
            "user": format_user(member),
            "moderator": format_user(moderator),
            "reason": discord.utils.escape_markdown(reason) if reason else None,
            "warnings": str(count),
        }
        await self._log(member.guild, LogEvent.WARN, fields)

    @commands.Cog.listener()
    async def on_warning_removed(self, moderator: discord.Member, warning: WarningEntry) -> None:
        fields: Fields = {
            "user": f"<@{warning.user_id}> (`{warning.user_name}`)",
            "moderator": format_user(moderator),
            "reason": discord.utils.escape_markdown(warning.reason) if warning.reason else None,
        }
        await self._log(moderator.guild, LogEvent.WARN, fields, title="moderation_warn_removed")

    async def _log_server_change(self, entry: discord.AuditLogEntry) -> None:
        event, title = SERVER_ACTIONS[entry.action]
        # The change itself is about the server, so it is logged without the name of an
        # author who opted out.
        author = entry.user if await self._participates(entry.user) else None
        fields: Fields = {
            "target": None if event is LogEvent.SERVER_SETTINGS else target_name(entry),
            "changes": format_changes(entry) if title.endswith("_update") else None,
            "author": format_user(author),
        }
        await self._log(entry.guild, event, fields, title=title)

    # --- members ---------------------------------------------------------------------------------

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        fields: Fields = {
            "user": format_user(member),
            "account_created": format_time(member.created_at),
        }
        await self._log(member.guild, LogEvent.MEMBER_JOIN, fields, subject=member)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member) -> None:
        if self.bot.user is not None and member.id == self.bot.user.id:
            return
        fields: Fields = {
            "user": format_user(member),
            "joined": format_time(member.joined_at) if member.joined_at else None,
            "roles": format_roles(member.roles[1:]),  # the first one is always @everyone
        }
        await self._log(member.guild, LogEvent.MEMBER_LEAVE, fields, subject=member)

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member) -> None:
        user = format_user(after)
        if before.nick != after.nick:
            fields: Fields = {
                "user": user,
                "before": _plain(before.nick),
                "after": _plain(after.nick),
            }
            await self._log(after.guild, LogEvent.MEMBER_NICKNAME, fields, subject=after)
        if before.roles != after.roles:
            added = [role for role in after.roles if role not in before.roles]
            removed = [role for role in before.roles if role not in after.roles]
            if added or removed:
                fields = {
                    "user": user,
                    "roles_added": format_roles(added),
                    "roles_removed": format_roles(removed),
                }
                await self._log(after.guild, LogEvent.MEMBER_ROLES, fields, subject=after)
        if before.premium_since is None and after.premium_since is not None:
            await self._log(after.guild, LogEvent.MEMBER_BOOST, {"user": user}, subject=after)

    # --- messages --------------------------------------------------------------------------------

    @commands.Cog.listener()
    async def on_raw_message_edit(self, payload: discord.RawMessageUpdateEvent) -> None:
        message, cached = payload.message, payload.cached_message
        if message.guild is None or message.author.bot or message.edited_at is None:
            return
        if cached is not None and cached.edited_at == message.edited_at:
            return  # a link preview or a pin, not an edit
        if discord.utils.utcnow() - message.edited_at > EDIT_FRESHNESS:
            return
        fields: Fields = {
            "user": format_user(message.author),
            "channel": f"<#{message.channel.id}>",
            "message": message.jump_url,
        }
        await self._log(
            message.guild,
            LogEvent.MESSAGE_EDIT,
            fields,
            subject=message.author,
            channel=message.channel,
        )

    @commands.Cog.listener()
    async def on_raw_message_delete(self, payload: discord.RawMessageDeleteEvent) -> None:
        guild = self.bot.get_guild(payload.guild_id) if payload.guild_id else None
        if guild is None:
            return
        # Discord does not say who wrote a deleted message: only recent ones are remembered.
        cached = payload.cached_message
        if cached is not None and cached.author.bot:
            return
        author = cached.author if cached else None
        fields: Fields = {
            "user": format_user(author),
            "channel": f"<#{payload.channel_id}>",
            "sent": format_time(discord.utils.snowflake_time(payload.message_id)),
        }
        await self._log(
            guild,
            LogEvent.MESSAGE_DELETE,
            fields,
            subject=author,
            channel=guild.get_channel_or_thread(payload.channel_id)
            or discord.Object(payload.channel_id),
        )

    @commands.Cog.listener()
    async def on_raw_bulk_message_delete(self, payload: discord.RawBulkMessageDeleteEvent) -> None:
        guild = self.bot.get_guild(payload.guild_id) if payload.guild_id else None
        if guild is None:
            return
        fields: Fields = {
            "channel": f"<#{payload.channel_id}>",
            "count": str(len(payload.message_ids)),
        }
        await self._log(
            guild,
            LogEvent.MESSAGE_BULK_DELETE,
            fields,
            channel=guild.get_channel_or_thread(payload.channel_id)
            or discord.Object(payload.channel_id),
        )

    # --- voice -----------------------------------------------------------------------------------

    @commands.Cog.listener()
    async def on_voice_state_update(
        self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState
    ) -> None:
        if member.bot or before.channel == after.channel:
            return  # muting, deafening, streaming...
        user = format_user(member)
        fields: Fields
        if before.channel is None:
            event, place = LogEvent.VOICE_JOIN, after.channel
            fields = {"user": user, "channel": f"<#{place.id}>" if place else None}
        elif after.channel is None:
            event, place = LogEvent.VOICE_LEAVE, before.channel
            fields = {"user": user, "channel": f"<#{place.id}>"}
        else:
            event, place = LogEvent.VOICE_MOVE, after.channel
            fields = {
                "user": user,
                "before": f"<#{before.channel.id}>",
                "after": f"<#{after.channel.id}>",
            }
        await self._log(member.guild, event, fields, subject=member, channel=place)


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(Logs(bot))
