"""Moderation: warnings, timeouts, kicks, bans and deleting messages.

Discord decides who can use each command: by default, whoever has its permission. Administrators
can change that in *Server Settings > Integrations*. On top of it, nobody can act on members with
a role as high as their own. The rules of each server are set in the dashboard.
"""

import datetime as dt
import logging
from collections.abc import Awaitable, Callable
from typing import Any

import discord
from discord import app_commands
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.ui import AbbyInteraction, command_description
from abbybot_bot.ui.audit import signed_reason
from abbybot_bot.ui.channels import send_safely
from abbybot_bot.ui.checks import guild_only
from abbybot_bot.ui.context import guild_settings
from abbybot_bot.ui.embeds import abby_embed
from abbybot_bot.ui.errors import RefusedError
from abbybot_bot.ui.translator import translated_text
from abbybot_core.db.models.moderation import REASON_LENGTH
from abbybot_core.deliveries import Delivery
from abbybot_core.guild_config import ModerationConfig, Penalty
from abbybot_core.i18n import Locale, t
from abbybot_core.services import Actor

log = logging.getLogger(__name__)

type Reason = app_commands.Range[str, 1, REASON_LENGTH]

TIMEOUTS = (5, 10, 60, 1440, 10080, 40320)  # minutes; the last one is Discord's maximum
MAX_CLEAR = 100
# How far back to look for the messages of one member.
CLEAR_SEARCH = 500
# Discord does not delete older messages in bulk.
BULK_DELETE_AGE = dt.timedelta(days=13, hours=23)
WARNINGS_SHOWN = 10

TIMEOUT_CHOICES = [
    app_commands.Choice(name=translated_text(t(f"duration.{m}"), f"duration.{m}"), value=m)
    for m in TIMEOUTS
]
DELETE_CHOICES = [
    app_commands.Choice(name=translated_text(t(f"duration.{m}"), f"duration.{m}"), value=m)
    for m in (60, 1440, 10080)
]
WHO = translated_text("Who", "params.member")
WHY = translated_text("Why. AbbyBot may tell the member", "params.reason")


def check_target(moderator: discord.Member, target: Any, *, acts: bool = True) -> None:
    """Raise :class:`RefusedError` if ``moderator`` may not act on ``target``.

    ``acts``: whether AbbyBot will do something to the member in Discord.
    """
    guild = moderator.guild
    if target.id == moderator.id:
        raise RefusedError("moderation.refused.self")
    if target.id == guild.me.id:
        raise RefusedError("moderation.refused.abbybot")
    if target.id == guild.owner_id:
        raise RefusedError("moderation.refused.owner")
    if not isinstance(target, discord.Member):
        return  # not in the server, so there are no roles to compare
    if moderator.id != guild.owner_id and target.top_role >= moderator.top_role:
        raise RefusedError("moderation.refused.same_role")
    if acts and target.top_role >= guild.me.top_role:
        raise RefusedError("moderation.refused.above_abbybot")


def require_permission(interaction: AbbyInteraction, name: str, locale: Locale) -> None:
    """AbbyBot herself needs the permission."""
    if not getattr(interaction.app_permissions, name):
        permission = t(f"moderation.permission.{name}", locale)
        raise RefusedError("moderation.refused.permission", permission=permission)


class Moderation(commands.Cog):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot

    async def _start(
        self, interaction: AbbyInteraction, *, needs_reason: bool = False, reason: str | None = None
    ) -> tuple[discord.Member, ModerationConfig, Locale]:
        """What every command does first. Answers are only for the moderator."""
        settings = await guild_settings(interaction)
        if settings is None or not isinstance(interaction.user, discord.Member):
            raise app_commands.NoPrivateMessage
        config = settings.config.moderation
        if not config.enabled:
            raise RefusedError("moderation.refused.disabled")
        if needs_reason and config.require_reason and not (reason and reason.strip()):
            raise RefusedError("moderation.refused.no_reason")
        await interaction.response.defer(ephemeral=True)
        return interaction.user, config, settings.locale

    async def _notify(
        self, member: Any, what: str, locale: Locale, reason: str | None, **values: Any
    ) -> bool:
        """Tell a member privately. Not to people who opted out of AbbyBot."""
        if (
            not isinstance(member, discord.Member)
            or member.bot
            or not await self.bot.services.users.participates(member.id)
        ):
            return False
        embed = abby_embed(
            description=t(f"moderation.dm.{what}", locale, server=member.guild.name, **values)
        )
        if reason:
            embed.add_field(name=t("logs.field.reason", locale), value=reason)
        return await send_safely(member, embed=embed) is Delivery.SENT

    async def _punish(
        self,
        what: str,
        target: Any,
        action: Callable[[], Awaitable[Any]],
        *,
        locale: Locale,
        notify: bool,
        reason: str | None,
        **values: Any,
    ) -> str:
        """Notify, act, and describe it to the moderator."""
        # Before acting: afterwards AbbyBot may not share a server with them anymore.
        told = notify and await self._notify(target, what, locale, reason, **values)
        try:
            await action()
        except discord.Forbidden:
            raise RefusedError("moderation.refused.forbidden") from None
        text = t(f"moderation.done.{what}", locale, user=target.mention, **values)
        if notify and not told:
            text += "\n" + t("moderation.not_told", locale)
        return text

    # --- warnings --------------------------------------------------------------------------------

    @app_commands.command(
        name="warn", description=command_description("Give a member a warning.", "warn")
    )
    @app_commands.describe(member=WHO, reason=WHY)
    @app_commands.default_permissions(moderate_members=True)
    @guild_only()
    async def warn(
        self, interaction: AbbyInteraction, member: discord.Member, reason: Reason | None = None
    ) -> None:
        moderator, config, locale = await self._start(interaction, needs_reason=True, reason=reason)
        check_target(moderator, member, acts=False)
        if member.bot:
            raise RefusedError("moderation.refused.bot")
        count = await self.bot.services.warnings.warn(
            member.guild.id,
            Actor(member.id, member.name),
            Actor(moderator.id, moderator.name),
            reason,
        )
        self.bot.dispatch("member_warned", member, moderator, reason, count)
        lines = [t("moderation.done.warn", locale, user=member.mention, count=count)]
        penalty = config.penalty(count)
        if config.notify and not await self._notify(member, "warn", locale, reason, count=count):
            lines.append(t("moderation.not_told", locale))
        if penalty is not None:
            lines.append(
                await self._apply(interaction, penalty, moderator, member, config, locale, count)
            )
        await interaction.followup.send("\n".join(lines), ephemeral=True)

    async def _apply(
        self,
        interaction: AbbyInteraction,
        penalty: Penalty,
        moderator: discord.Member,
        member: discord.Member,
        config: ModerationConfig,
        locale: Locale,
        count: int,
    ) -> str:
        """The automatic consequence of a warning. The warning stays even if this fails."""
        reason = t("moderation.automatic", locale, count=count)
        signed = signed_reason(moderator, reason)
        actions: dict[Penalty, Callable[[], Awaitable[Any]]] = {
            Penalty.TIMEOUT: lambda: member.timeout(
                dt.timedelta(minutes=config.timeout_minutes), reason=signed
            ),
            Penalty.KICK: lambda: member.kick(reason=signed),
            Penalty.BAN: lambda: member.ban(reason=signed, delete_message_seconds=0),
        }
        permission = "moderate" if penalty is Penalty.TIMEOUT else penalty.value
        values = (
            {"duration": t(f"duration.{config.timeout_minutes}", locale)}
            if penalty is Penalty.TIMEOUT
            else {}
        )
        try:
            require_permission(interaction, f"{permission}_members", locale)
            check_target(moderator, member)
            if penalty is Penalty.TIMEOUT:
                refuse_administrators(member)
            return await self._punish(
                penalty.value,
                member,
                actions[penalty],
                locale=locale,
                notify=config.notify,
                reason=reason,
                **values,
            )
        except RefusedError as error:
            why = t(error.key, locale, **error.params)
            return t("moderation.automatic_failed", locale, why=why)

    @app_commands.command(
        name="warnings",
        description=command_description("See the warnings of a member.", "warnings"),
    )
    @app_commands.describe(user=WHO)
    @app_commands.default_permissions(moderate_members=True)
    @guild_only()
    async def warnings(self, interaction: AbbyInteraction, user: discord.User) -> None:
        moderator, _, locale = await self._start(interaction)
        service, guild_id = self.bot.services.warnings, moderator.guild.id
        total = await service.count(guild_id, user.id)
        embed = abby_embed(t("moderation.list.title", locale, user=user.name, count=total))
        if total == 0:
            embed.description = t("moderation.list.empty", locale)
        someone = t("moderation.list.someone", locale)
        for warning in await service.latest(guild_id, user.id, limit=WARNINGS_SHOWN):
            by = f"<@{warning.moderator_id}>" if warning.moderator_id else someone
            embed.add_field(
                name=f"#{warning.id}",
                value=f"{warning.reason or t('moderation.list.no_reason', locale)}\n"
                f"{by}, {discord.utils.format_dt(warning.at, 'd')}",
                inline=False,
            )
        if total > WARNINGS_SHOWN:
            embed.set_footer(text=t("moderation.list.more", locale, count=WARNINGS_SHOWN))
        await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(
        name="unwarn", description=command_description("Remove a warning.", "unwarn")
    )
    @app_commands.describe(
        number=translated_text("Its number, as shown by /warnings", "params.warning")
    )
    @app_commands.default_permissions(moderate_members=True)
    @guild_only()
    async def unwarn(
        self, interaction: AbbyInteraction, number: app_commands.Range[int, 1, 2**53 - 1]
    ) -> None:
        moderator, _, locale = await self._start(interaction)
        removed = await self.bot.services.warnings.remove(moderator.guild.id, number)
        if removed is None:
            raise RefusedError("moderation.refused.no_warning", number=number)
        self.bot.dispatch("warning_removed", moderator, removed)
        await interaction.followup.send(
            t("moderation.done.unwarn", locale, number=number, user=f"<@{removed.user_id}>"),
            ephemeral=True,
        )

    # --- timeouts, kicks and bans ----------------------------------------------------------------

    @app_commands.command(
        name="timeout",
        description=command_description("Stop a member from talking for a while.", "timeout"),
    )
    @app_commands.describe(
        member=WHO, duration=translated_text("For how long", "params.duration"), reason=WHY
    )
    @app_commands.choices(duration=TIMEOUT_CHOICES)
    @app_commands.default_permissions(moderate_members=True)
    @guild_only()
    async def timeout(
        self,
        interaction: AbbyInteraction,
        member: discord.Member,
        duration: app_commands.Choice[int],
        reason: Reason | None = None,
    ) -> None:
        moderator, config, locale = await self._start(interaction, needs_reason=True, reason=reason)
        require_permission(interaction, "moderate_members", locale)
        check_target(moderator, member)
        refuse_administrators(member)
        text = await self._punish(
            "timeout",
            member,
            lambda: member.timeout(
                dt.timedelta(minutes=duration.value), reason=signed_reason(moderator, reason)
            ),
            locale=locale,
            notify=config.notify,
            reason=reason,
            duration=t(f"duration.{duration.value}", locale),
        )
        await interaction.followup.send(text, ephemeral=True)

    @app_commands.command(
        name="untimeout",
        description=command_description("End a member's timeout.", "untimeout"),
    )
    @app_commands.describe(member=WHO)
    @app_commands.default_permissions(moderate_members=True)
    @guild_only()
    async def untimeout(self, interaction: AbbyInteraction, member: discord.Member) -> None:
        moderator, _, locale = await self._start(interaction)
        require_permission(interaction, "moderate_members", locale)
        check_target(moderator, member)
        if not member.is_timed_out():
            raise RefusedError("moderation.refused.not_timed_out")
        text = await self._punish(
            "untimeout",
            member,
            lambda: member.timeout(None, reason=signed_reason(moderator, None)),
            locale=locale,
            notify=False,
            reason=None,
        )
        await interaction.followup.send(text, ephemeral=True)

    @app_commands.command(
        name="kick", description=command_description("Kick a member out of the server.", "kick")
    )
    @app_commands.describe(member=WHO, reason=WHY)
    @app_commands.default_permissions(kick_members=True)
    @guild_only()
    async def kick(
        self, interaction: AbbyInteraction, member: discord.Member, reason: Reason | None = None
    ) -> None:
        moderator, config, locale = await self._start(interaction, needs_reason=True, reason=reason)
        require_permission(interaction, "kick_members", locale)
        check_target(moderator, member)
        text = await self._punish(
            "kick",
            member,
            lambda: member.kick(reason=signed_reason(moderator, reason)),
            locale=locale,
            notify=config.notify,
            reason=reason,
        )
        await interaction.followup.send(text, ephemeral=True)

    @app_commands.command(
        name="ban",
        description=command_description("Ban someone, even if they already left.", "ban"),
    )
    @app_commands.describe(
        user=WHO,
        reason=WHY,
        delete_messages=translated_text("Also delete their latest messages", "params.delete"),
    )
    @app_commands.rename(delete_messages="delete")
    @app_commands.choices(delete_messages=DELETE_CHOICES)
    @app_commands.default_permissions(ban_members=True)
    @guild_only()
    async def ban(
        self,
        interaction: AbbyInteraction,
        user: discord.User,
        reason: Reason | None = None,
        delete_messages: app_commands.Choice[int] | None = None,
    ) -> None:
        moderator, config, locale = await self._start(interaction, needs_reason=True, reason=reason)
        require_permission(interaction, "ban_members", locale)
        check_target(moderator, user)
        text = await self._punish(
            "ban",
            user,
            lambda: moderator.guild.ban(
                user,
                reason=signed_reason(moderator, reason),
                delete_message_seconds=delete_messages.value * 60 if delete_messages else 0,
            ),
            locale=locale,
            notify=config.notify and isinstance(user, discord.Member),
            reason=reason,
        )
        await interaction.followup.send(text, ephemeral=True)

    @app_commands.command(
        name="unban", description=command_description("Lift someone's ban.", "unban")
    )
    @app_commands.describe(user=translated_text("Their user ID", "params.user_id"), reason=WHY)
    @app_commands.default_permissions(ban_members=True)
    @guild_only()
    async def unban(
        self, interaction: AbbyInteraction, user: discord.User, reason: Reason | None = None
    ) -> None:
        moderator, _, locale = await self._start(interaction)
        require_permission(interaction, "ban_members", locale)
        try:
            text = await self._punish(
                "unban",
                user,
                lambda: moderator.guild.unban(user, reason=signed_reason(moderator, reason)),
                locale=locale,
                notify=False,
                reason=reason,
            )
        except discord.NotFound:
            raise RefusedError("moderation.refused.not_banned") from None
        await interaction.followup.send(text, ephemeral=True)

    # --- messages --------------------------------------------------------------------------------

    @app_commands.command(
        name="clear",
        description=command_description("Delete the latest messages of this channel.", "clear"),
    )
    @app_commands.describe(
        amount=translated_text("How many, up to 100", "params.amount"),
        user=translated_text("Only messages of this person", "params.only_from"),
    )
    @app_commands.default_permissions(manage_messages=True)
    @guild_only()
    async def clear(
        self,
        interaction: AbbyInteraction,
        amount: app_commands.Range[int, 1, MAX_CLEAR],
        user: discord.User | None = None,
    ) -> None:
        moderator, _, locale = await self._start(interaction)
        for permission in ("manage_messages", "read_message_history"):
            require_permission(interaction, permission, locale)
        channel: Any = interaction.channel
        oldest = discord.utils.utcnow() - BULK_DELETE_AGE
        chosen: list[discord.Message] = []
        async for message in channel.history(limit=CLEAR_SEARCH, before=interaction.created_at):
            if len(chosen) == amount or message.created_at < oldest:
                break
            if not message.pinned and (user is None or message.author.id == user.id):
                chosen.append(message)
        if not chosen:
            raise RefusedError("moderation.refused.no_messages")
        try:
            await channel.delete_messages(chosen, reason=signed_reason(moderator, None))
        except discord.Forbidden:
            raise RefusedError("moderation.refused.forbidden") from None
        await interaction.followup.send(
            t("moderation.done.clear", locale, count=len(chosen)), ephemeral=True
        )


def refuse_administrators(member: discord.Member) -> None:
    if member.guild_permissions.administrator:
        raise RefusedError("moderation.refused.administrator")


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(Moderation(bot))
