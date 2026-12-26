"""Leaving a server when an administrator asks for it in the dashboard."""

import logging
from collections.abc import Iterator

import discord
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.requests import RequestListener
from abbybot_bot.ui.channels import GuildMessageable, configured_channel, send_safely
from abbybot_bot.ui.embeds import abby_embed
from abbybot_core.deliveries import Delivery
from abbybot_core.departures import Departure, DepartureRequest, RedisDepartures
from abbybot_core.guild_config import GuildConfig
from abbybot_core.i18n import DEFAULT_LOCALE, t

log = logging.getLogger(__name__)

# Channels that refused the message before giving up.
ATTEMPTS = 3


def notice_channels(guild: discord.Guild, config: GuildConfig) -> Iterator[GuildMessageable]:
    """Where to say goodbye, best first: Discord's own notices, the logs, any other channel."""
    logs = [config.log_server, config.log_moderation]
    candidates = [
        guild.system_channel,
        *(configured_channel(guild, module.channel_id) for module in logs if module.enabled),
        *guild.text_channels,
    ]
    seen: set[int] = set()
    for channel in candidates:
        if channel is None or channel.id in seen:
            continue
        seen.add(channel.id)
        can = channel.permissions_for(guild.me)
        if can.view_channel and can.send_messages and can.embed_links:
            yield channel


class DeparturesCog(commands.Cog, name="Departures"):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot
        self._requests = RequestListener(bot, RedisDepartures, self.leave)

    async def cog_load(self) -> None:
        self._requests.start()

    async def cog_unload(self) -> None:
        self._requests.stop()

    async def leave(self, request: DepartureRequest) -> Departure:
        guild = self.bot.get_guild(request.guild_id)
        if guild is None:
            return Departure.FAILED
        told = await self._say_goodbye(guild, request)
        await guild.leave()
        log.info("Left guild %s (%s), as asked in the dashboard", guild.name, guild.id)
        # Also done when Discord confirms it, but the dashboard reads this right after the answer.
        await self.bot.services.guilds.mark_left(guild.id)
        return Departure.LEFT if told else Departure.LEFT_SILENTLY

    async def _say_goodbye(self, guild: discord.Guild, request: DepartureRequest) -> bool:
        """Never stops the departure: whoever asked for it wants AbbyBot out."""
        try:
            settings = await self.bot.services.guilds.get_settings(guild.id)
            locale = settings.locale if settings else DEFAULT_LOCALE
            config = settings.config if settings else GuildConfig()
            if await self.bot.services.users.participates(request.user_id):
                name = discord.utils.escape_markdown(request.user_name)
                who = f"<@{request.user_id}> ({name})"
            else:
                who = t("departure.someone", locale)
            embed = abby_embed(t("departure.title", locale), t("departure.text", locale, user=who))
            if request.reason:
                embed.add_field(name=t("departure.reason", locale), value=request.reason)
            for _, channel in zip(range(ATTEMPTS), notice_channels(guild, config), strict=False):
                sent = await send_safely(
                    channel, embed=embed, allowed_mentions=discord.AllowedMentions.none()
                )
                if sent is Delivery.SENT:
                    return True
        except Exception:
            log.exception(
                "Could not say goodbye in guild %s", guild.id, extra={"guild_id": guild.id}
            )
        return False


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(DeparturesCog(bot))
