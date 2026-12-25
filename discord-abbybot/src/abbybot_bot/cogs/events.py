"""AbbyBot's automatic reactions: being mentioned and deleted messages.

Both respect the guild's ``events_enabled`` toggle (set in the dashboard) and the author's
participation choice (/privacy).
"""

import logging

import discord
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.ui.convert import guild_info
from abbybot_core.services import GuildSettings

log = logging.getLogger(__name__)


class Events(commands.Cog):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot

    async def _settings_if_enabled(self, guild: discord.Guild) -> GuildSettings | None:
        settings = await self.bot.services.guilds.get_or_register(guild_info(guild))
        return settings if settings.events_enabled else None

    @staticmethod
    async def _say(channel: discord.abc.Messageable, text: str, author: discord.abc.User) -> None:
        try:
            await channel.send(text, allowed_mentions=discord.AllowedMentions(users=[author]))
        except discord.Forbidden:
            log.debug("No permission to talk in channel %s", getattr(channel, "id", "?"))

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None or self.bot.user is None:
            return
        if self.bot.user not in message.mentions:
            return
        if (await self.bot.get_context(message)).valid:
            return  # an owner command like "@AbbyBot sync", not a call for attention

        settings = await self._settings_if_enabled(message.guild)
        if settings is None:
            return
        reply = await self.bot.services.mentions.handle_mention(
            message.guild.id,
            message.author.id,
            settings.locale,
            user_mention=message.author.mention,
        )
        if reply is not None:
            await self._say(message.channel, reply.text, message.author)

    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None:
            return
        settings = await self._settings_if_enabled(message.guild)
        if settings is None:
            return
        text = await self.bot.services.reactions.deleted_message(
            message.author.id, settings.locale, user_mention=message.author.mention
        )
        if text is not None:
            await self._say(message.channel, text, message.author)


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(Events(bot))
