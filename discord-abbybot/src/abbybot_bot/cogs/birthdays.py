"""Birthdays: /birthday, and the message on the day in the servers that turned it on."""

import datetime as dt
import logging
from zoneinfo import ZoneInfo

import discord
from discord import app_commands
from discord.ext import commands, tasks

from abbybot_bot.bot import AbbyBot
from abbybot_bot.cogs.greetings import CONTENT_LIMIT, greet, greeting_text
from abbybot_bot.ui import AbbyInteraction, command_description, resolve_locale
from abbybot_bot.ui.channels import configured_channel, send_safely
from abbybot_bot.ui.checks import guild_only
from abbybot_bot.ui.context import guild_settings
from abbybot_bot.ui.embeds import abby_embed
from abbybot_bot.ui.errors import RefusedError
from abbybot_bot.ui.translator import translated_text
from abbybot_core.deliveries import Delivery
from abbybot_core.i18n import Locale, t
from abbybot_core.services.birthdays import Celebration, birthday

log = logging.getLogger(__name__)

# People with a message of their own. More on the same day share the last one.
OWN_MESSAGES = 10
UPCOMING = 10

MONTH_CHOICES = [
    app_commands.Choice(name=translated_text(t(f"month.{n}"), f"month.{n}"), value=n)
    for n in range(1, 13)
]


def date_text(date: dt.date, locale: Locale) -> str:
    return t("birthday.date", locale, day=date.day, month=t(f"month.{date.month}", locale))


class Birthdays(
    commands.GroupCog,
    group_name="birthday",
    group_description=command_description("Your birthday, and those of the server.", "birthday"),
):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot
        super().__init__()

    async def cog_load(self) -> None:
        self.celebrate.start()

    async def cog_unload(self) -> None:
        self.celebrate.cancel()

    # --- the message on the day ------------------------------------------------------------------

    @tasks.loop(minutes=5)
    async def celebrate(self) -> None:
        try:
            await self.celebrate_due(discord.utils.utcnow())
        except Exception:  # an exception would stop the loop for good
            log.exception("Could not look for birthdays")

    @celebrate.before_loop
    async def _wait(self) -> None:
        await self.bot.wait_until_ready()

    async def celebrate_due(self, now: dt.datetime) -> None:
        people: dict[dt.date, set[int]] = {}
        for celebration in await self.bot.services.birthdays.due(now):
            guild = self.bot.get_guild(celebration.guild_id)
            if guild is None or guild.unavailable:
                continue  # another process has it, or Discord is failing: later
            today = celebration.today
            if today not in people:
                people[today] = await self.bot.services.birthdays.of_day(today)
            # Claimed before writing, so a crash never repeats the messages.
            if not await self.bot.services.birthdays.claim(celebration):
                continue
            members = [m for id_ in sorted(people[today]) if (m := guild.get_member(id_))]
            if members:
                try:
                    result = await self._congratulate(guild, members, celebration)
                    await self.bot.deliveries.record(guild.id, "birthday", result)
                except Exception:
                    log.exception(
                        "Could not celebrate birthdays in guild %s",
                        guild.id,
                        extra={"guild_id": guild.id},
                    )

    @staticmethod
    async def _congratulate(
        guild: discord.Guild, members: list[discord.Member], celebration: Celebration
    ) -> Delivery:
        config, locale = celebration.config, celebration.locale
        for member in members[:OWN_MESSAGES]:
            text = greeting_text(config.message, "greetings.birthday", locale, member)
            result = await greet(member, config, text, mention=True)
            if result is not Delivery.SENT:
                return result
        rest = members[OWN_MESSAGES:]
        channel = configured_channel(guild, config.channel_id)
        if rest and channel is not None:
            text = t("greetings.many_birthday", locale, users=", ".join(m.mention for m in rest))
            return await send_safely(
                channel,
                content=text[:CONTENT_LIMIT],
                allowed_mentions=discord.AllowedMentions(everyone=False, roles=False, users=rest),
            )
        return Delivery.SENT

    # --- commands --------------------------------------------------------------------------------

    @app_commands.command(
        name="set", description=command_description("Tell AbbyBot your birthday.", "birthday_set")
    )
    @app_commands.describe(
        day=translated_text("Day", "params.day"), month=translated_text("Month", "params.month")
    )
    @app_commands.choices(month=MONTH_CHOICES)
    async def set(
        self,
        interaction: AbbyInteraction,
        day: app_commands.Range[int, 1, 31],
        month: app_commands.Choice[int],
    ) -> None:
        locale = await resolve_locale(interaction)
        try:
            date = birthday(day, month.value)
        except ValueError:
            raise RefusedError("birthday.invalid") from None
        await self.bot.services.users.set_birthday(interaction.user.id, date)
        await interaction.response.send_message(
            t("birthday.saved", locale, date=date_text(date, locale)), ephemeral=True
        )

    @app_commands.command(
        name="remove",
        description=command_description("Make AbbyBot forget your birthday.", "birthday_remove"),
    )
    async def remove(self, interaction: AbbyInteraction) -> None:
        locale = await resolve_locale(interaction)
        await self.bot.services.users.set_birthday(interaction.user.id, None)
        await interaction.response.send_message(t("birthday.removed", locale), ephemeral=True)

    @app_commands.command(
        name="upcoming",
        description=command_description(
            "See the next birthdays of this server.", "birthday_upcoming"
        ),
    )
    @guild_only()
    async def upcoming(self, interaction: AbbyInteraction) -> None:
        settings = await guild_settings(interaction)
        if settings is None or interaction.guild is None:
            raise app_commands.NoPrivateMessage
        locale = settings.locale
        today = dt.datetime.now(ZoneInfo(settings.config.birthday.timezone)).date()
        found = await self.bot.services.birthdays.upcoming(
            [m.id for m in interaction.guild.members if not m.bot], today, limit=UPCOMING
        )
        lines = []
        for user_id, date in found:
            days = (date - today).days
            when = t(
                "birthday.today"
                if days == 0
                else "birthday.in_day"
                if days == 1
                else "birthday.in_days",
                locale,
                count=days,
            )
            lines.append(f"**{date_text(date, locale)}**: <@{user_id}> ({when})")
        embed = abby_embed(
            t("birthday.upcoming", locale), "\n".join(lines) or t("birthday.none", locale)
        )
        await interaction.response.send_message(embed=embed)


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(Birthdays(bot))
