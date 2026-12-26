"""Test messages asked for in the dashboard. They take the same path as the real ones."""

import discord
from discord.ext import commands
from pydantic import ValidationError

from abbybot_bot.bot import AbbyBot
from abbybot_bot.cogs.greetings import CONTENT_LIMIT, greet, greeting_text
from abbybot_bot.cogs.logs import COLOURS
from abbybot_bot.requests import RequestListener
from abbybot_bot.ui.channels import configured_channel, send_safely
from abbybot_core.deliveries import Delivery
from abbybot_core.guild_config import (
    BirthdayConfig,
    GoodbyeConfig,
    LogCategory,
    LogConfig,
    WelcomeConfig,
)
from abbybot_core.i18n import t
from abbybot_core.samples import RedisSamples, SampleKind, SampleRequest


class Samples(commands.Cog):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot
        self._requests = RequestListener(bot, RedisSamples, self.send)

    async def cog_load(self) -> None:
        self._requests.start()

    async def cog_unload(self) -> None:
        self._requests.stop()

    async def send(self, request: SampleRequest) -> Delivery:
        guild = self.bot.get_guild(request.guild_id)
        member = guild.get_member(request.user_id) if guild is not None else None
        if guild is None or member is None:
            return Delivery.FAILED
        locale = request.locale
        channel_id: int | None = None
        try:
            if request.kind in (SampleKind.WELCOME, SampleKind.WELCOME_DM):
                welcome = WelcomeConfig.model_validate(request.config)
                if request.kind is SampleKind.WELCOME_DM:
                    text = greeting_text(welcome.dm_message, "greetings.dm", locale, member)
                    # Not recorded: a member who does not accept messages is not a problem.
                    return await send_safely(member, content=text[:CONTENT_LIMIT])
                text = greeting_text(welcome.message, "greetings.welcome", locale, member)
                result = await greet(member, welcome, text, mention=True)
                channel_id = welcome.channel_id
            elif request.kind is SampleKind.GOODBYE:
                goodbye = GoodbyeConfig.model_validate(request.config)
                text = greeting_text(goodbye.message, "greetings.goodbye", locale, member)
                result = await greet(member, goodbye, text, mention=False)
                channel_id = goodbye.channel_id
            elif request.kind is SampleKind.BIRTHDAY:
                birthday = BirthdayConfig.model_validate(request.config)
                text = greeting_text(birthday.message, "greetings.birthday", locale, member)
                result = await greet(member, birthday, text, mention=True)
                channel_id = birthday.channel_id
            else:
                logs = LogConfig.model_validate(request.config)
                result = await self._send_log(guild, member, request, logs)
                channel_id = logs.channel_id
        except ValidationError:
            return Delivery.FAILED
        await self._record(request, channel_id, result)
        return result

    @staticmethod
    async def _send_log(
        guild: discord.Guild, member: discord.Member, request: SampleRequest, config: LogConfig
    ) -> Delivery:
        channel = configured_channel(guild, config.channel_id)
        if channel is None:
            return Delivery.CHANNEL_MISSING
        category = LogCategory(request.kind.value.removeprefix("log_"))
        embed = discord.Embed(
            title=t("logs.sample_title", request.locale),
            description=t(f"logs.sample.{category.value}", request.locale, user=member.mention),
            colour=COLOURS[category],
            timestamp=discord.utils.utcnow(),
        )
        return await send_safely(
            channel, embed=embed, allowed_mentions=discord.AllowedMentions.none()
        )

    async def _record(
        self, request: SampleRequest, channel_id: int | None, result: Delivery
    ) -> None:
        """The result only says something about the real messages if they use this channel."""
        settings = await self.bot.services.guilds.get_settings(request.guild_id)
        if settings is None:
            return
        saved = getattr(settings.config, request.kind.module)
        if saved.enabled and saved.channel_id == channel_id:
            await self.bot.deliveries.record(request.guild_id, request.kind.module, result)


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(Samples(bot))
