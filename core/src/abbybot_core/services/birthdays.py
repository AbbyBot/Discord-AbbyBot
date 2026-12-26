"""Birthdays: when to celebrate them in each guild, and whose they are.

Only the day and the month are asked for. They are stored as a date in ``NO_YEAR``.
"""

import datetime as dt
from collections.abc import Collection
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from abbybot_core.db import Database
from abbybot_core.guild_config import BirthdayConfig, GuildConfig
from abbybot_core.i18n import Locale
from abbybot_core.repositories import GuildRepository, UserRepository

NO_YEAR = 2000  # a leap year, so February 29 is valid


def birthday(day: int, month: int) -> dt.date:
    """Raises ``ValueError`` for days that do not exist."""
    return dt.date(NO_YEAR, month, day)


def celebrated_in(date: dt.date, year: int) -> dt.date:
    """In years without a February 29, it is celebrated the day before."""
    try:
        return date.replace(year=year)
    except ValueError:
        return dt.date(year, 2, 28)


def next_time(date: dt.date, today: dt.date) -> dt.date:
    this_year = celebrated_in(date, today.year)
    return this_year if this_year >= today else celebrated_in(date, today.year + 1)


@dataclass(frozen=True, slots=True)
class Celebration:
    """A guild where it is time to congratulate today's people."""

    guild_id: int
    locale: Locale
    config: BirthdayConfig
    today: dt.date


class BirthdayService:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def due(self, now: dt.datetime) -> list[Celebration]:
        """Guilds past their chosen hour that have not celebrated today yet.

        Being late is fine: a bot that was off at that hour catches up during the same day.
        """
        async with self._database.session() as session:
            rows = await GuildRepository(session).celebrating()
        result = []
        for row in rows:
            config = GuildConfig.parse(row.settings).birthday
            if not config.enabled:
                continue  # stored settings that are no longer valid
            local = now.astimezone(ZoneInfo(config.timezone))
            today = local.date()
            if local.hour >= config.hour and row.birthdays_on != today:
                result.append(Celebration(row.id, Locale.parse(row.locale), config, today))
        return result

    async def claim(self, celebration: Celebration) -> bool:
        """Take care of a celebration. ``False`` if it was already done."""
        async with self._database.session() as session:
            return await GuildRepository(session).claim_birthdays(
                celebration.guild_id, celebration.today
            )

    async def of_day(self, today: dt.date) -> set[int]:
        """Everyone who celebrates today, in any guild."""
        dates = [today.replace(year=NO_YEAR)]
        leap = birthday(29, 2)
        if celebrated_in(leap, today.year) == today:
            dates.append(leap)
        async with self._database.session() as session:
            return await UserRepository(session).born_on(dates)

    async def upcoming(
        self, user_ids: Collection[int], today: dt.date, *, limit: int
    ) -> list[tuple[int, dt.date]]:
        """The next birthdays among these users, as ``(user, when)``."""
        async with self._database.session() as session:
            birthdays = await UserRepository(session).birthdays_of(user_ids)
        dated = [(user_id, next_time(date, today)) for user_id, date in birthdays.items()]
        return sorted(dated, key=lambda item: (item[1], item[0]))[:limit]
