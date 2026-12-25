"""Welcome and goodbye messages, and roles given to new members.

Configured in the dashboard. Members who opted out (/privacy) are left alone.
"""

import logging

import discord
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.ui.channels import configured_channel, send_safely
from abbybot_bot.ui.convert import guild_info
from abbybot_bot.ui.embeds import abby_embed
from abbybot_core.guild_config import AutoroleConfig, GoodbyeConfig, render_message
from abbybot_core.i18n import Locale, messages
from abbybot_core.services import GuildSettings

log = logging.getLogger(__name__)

EMBED_LIMIT = 4096
CONTENT_LIMIT = 2000


def greeting_text(
    template: str | None, default_key: str, locale: Locale, member: discord.Member
) -> str:
    """The admin's message, or AbbyBot's default one, filled in for ``member``."""
    return render_message(
        template or messages(locale)[default_key],
        user_mention=member.mention,
        user_name=discord.utils.escape_markdown(member.display_name),
        server=member.guild.name,
        member_count=member.guild.member_count or 0,
    )


class Greetings(commands.Cog):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot

    async def _settings_for(self, member: discord.Member) -> GuildSettings | None:
        """The guild's settings, or ``None`` when this member must be left alone."""
        if member.bot or not await self.bot.services.users.participates(member.id):
            return None
        return await self.bot.services.guilds.get_or_register(guild_info(member.guild))

    @staticmethod
    async def _greet(
        member: discord.Member, config: GoodbyeConfig, text: str, *, mention: bool
    ) -> None:
        channel = configured_channel(member.guild, config.channel_id)
        if channel is None:
            return
        # Admin text never pings @everyone or roles, only the member who just joined.
        allowed = discord.AllowedMentions(
            everyone=False, roles=False, users=[member] if mention else False
        )
        if not config.embed:
            await send_safely(channel, content=text[:CONTENT_LIMIT], allowed_mentions=allowed)
            return
        embed = abby_embed(description=text[:EMBED_LIMIT])
        embed.set_thumbnail(url=member.display_avatar.url)
        # Mentions inside embeds do not notify, so the ping goes outside.
        content = member.mention if mention else None
        await send_safely(channel, content=content, embed=embed, allowed_mentions=allowed)

    @staticmethod
    async def _give_roles(member: discord.Member, config: AutoroleConfig) -> None:
        if not config.enabled:
            return
        me = member.guild.me
        if not me.guild_permissions.manage_roles:
            log.info("Autorole skipped in guild %s: missing Manage Roles", member.guild.id)
            return
        roles = [
            role
            for role_id in config.role_ids
            if (role := member.guild.get_role(role_id)) is not None
            and not role.managed
            and role < me.top_role
        ]
        if not roles:
            return
        try:
            await member.add_roles(*roles, reason="AbbyBot autorole")
        except discord.HTTPException:
            log.warning("Autorole failed in guild %s", member.guild.id, exc_info=True)

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        settings = await self._settings_for(member)
        if settings is None:
            return
        # Members still going through the server's rules screening get their roles after it.
        if not member.pending:
            await self._give_roles(member, settings.config.autorole)
        welcome = settings.config.welcome
        if welcome.enabled:
            text = greeting_text(welcome.message, "greetings.welcome", settings.locale, member)
            await self._greet(member, welcome, text, mention=True)
        if welcome.dm_enabled:
            text = greeting_text(welcome.dm_message, "greetings.dm", settings.locale, member)
            await send_safely(member, content=text[:CONTENT_LIMIT])

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member) -> None:
        if before.pending and not after.pending:
            settings = await self._settings_for(after)
            if settings is not None:
                await self._give_roles(after, settings.config.autorole)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member) -> None:
        if self.bot.user is not None and member.id == self.bot.user.id:
            return
        settings = await self._settings_for(member)
        if settings is None or not settings.config.goodbye.enabled:
            return
        goodbye = settings.config.goodbye
        text = greeting_text(goodbye.message, "greetings.goodbye", settings.locale, member)
        await self._greet(member, goodbye, text, mention=False)


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(Greetings(bot))
