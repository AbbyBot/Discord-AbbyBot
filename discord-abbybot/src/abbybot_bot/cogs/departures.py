"""Leaving a server: an administrator, or the people who run AbbyBot, asked for it."""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Iterator

import discord
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.requests import RequestListener
from abbybot_bot.ui.channels import GuildMessageable, configured_channel, send_safely
from abbybot_bot.ui.convert import locale_from_discord
from abbybot_bot.ui.embeds import abby_embed
from abbybot_core.deliveries import Delivery
from abbybot_core.departures import Departure, DepartureRequest, RedisDepartures
from abbybot_core.guild_config import GuildConfig
from abbybot_core.i18n import Locale, t

log = logging.getLogger(__name__)

# Channels that refused the message before giving up.
ATTEMPTS = 3
BLOCKS_EVERY = 600.0  # seconds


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


async def announce(
    bot: AbbyBot, guild: discord.Guild, describe: Callable[[Locale], Awaitable[discord.Embed]]
) -> bool:
    """Say goodbye. It never stops the departure: whoever asked for it wants AbbyBot out."""
    try:
        settings = await bot.services.guilds.get_settings(guild.id)
        locale = settings.locale if settings else locale_from_discord(guild.preferred_locale)
        config = settings.config if settings else GuildConfig()
        embed = await describe(locale)
        for _, channel in zip(range(ATTEMPTS), notice_channels(guild, config), strict=False):
            sent = await send_safely(
                channel, embed=embed, allowed_mentions=discord.AllowedMentions.none()
            )
            if sent is Delivery.SENT:
                return True
    except Exception:
        log.exception("Could not say goodbye in guild %s", guild.id, extra={"guild_id": guild.id})
    return False


async def leave_if_blocked(bot: AbbyBot, guild: discord.Guild) -> bool:
    """Someone added AbbyBot to a server where she may not be, or it was blocked while she was off.

    To be checked before anything about the server is saved.
    """
    if not await bot.services.oversight.is_blocked(guild.id):
        return False

    async def describe(locale: Locale) -> discord.Embed:
        return abby_embed(t("departure.title", locale), t("departure.blocked", locale))

    log.info("Leaving guild %s: it is blocked", guild.id)
    await announce(bot, guild, describe)
    await guild.leave()
    await bot.services.guilds.mark_left(guild.id)
    await bot.services.oversight.left(guild.id)
    return True


class DeparturesCog(commands.Cog, name="Departures"):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot
        self._requests = RequestListener(bot, RedisDepartures, self.leave)
        self._blocks: asyncio.Task[None] | None = None

    async def cog_load(self) -> None:
        self._requests.start()
        self._blocks = asyncio.create_task(self._watch_blocks())

    async def cog_unload(self) -> None:
        self._requests.stop()
        if self._blocks is not None:
            self._blocks.cancel()

    async def _watch_blocks(self) -> None:
        """For servers blocked while the bot could not be asked to leave."""
        while True:
            await asyncio.sleep(BLOCKS_EVERY)
            try:
                await self.leave_blocked()
            except Exception:
                log.exception("Could not look for blocked guilds")

    async def leave_blocked(self) -> None:
        for guild_id in await self.bot.services.oversight.blocked_among(
            [guild.id for guild in self.bot.guilds]
        ):
            guild = self.bot.get_guild(guild_id)
            if guild is not None:
                await leave_if_blocked(self.bot, guild)

    async def leave(self, request: DepartureRequest) -> Departure:
        guild = self.bot.get_guild(request.guild_id)
        if guild is None:
            return Departure.FAILED

        async def describe(locale: Locale) -> discord.Embed:
            text = (
                t("departure.team", locale)
                if request.by_team
                else t("departure.text", locale, user=await self._who(request, locale))
            )
            embed = abby_embed(t("departure.title", locale), text)
            if request.reason:
                embed.add_field(name=t("departure.reason", locale), value=request.reason)
            return embed

        told = request.announce and await announce(self.bot, guild, describe)
        await guild.leave()
        log.info(
            "Left guild %s (%s), as asked in the %s",
            guild.name,
            guild.id,
            "internal panel" if request.by_team else "dashboard",
        )
        # Also done when Discord confirms it, but the dashboard reads this right after the answer.
        await self.bot.services.guilds.mark_left(guild.id)
        return Departure.LEFT if told else Departure.LEFT_SILENTLY

    async def _who(self, request: DepartureRequest, locale: Locale) -> str:
        if not await self.bot.services.users.participates(request.user_id):
            return t("departure.someone", locale)
        name = discord.utils.escape_markdown(request.user_name)
        return f"<@{request.user_id}> ({name})"


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(DeparturesCog(bot))
