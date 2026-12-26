import datetime as dt

import pytest

from abbybot_core.cache import MemoryCache
from abbybot_core.db import Database
from abbybot_core.guild_config import BirthdayConfig, GuildConfig
from abbybot_core.repositories import GuildInfo
from abbybot_core.services import Services
from abbybot_core.services.birthdays import birthday, celebrated_in, next_time

LEAP = birthday(29, 2)
GUILD = GuildInfo(90001, "G", 1, 1)


def test_dates() -> None:
    with pytest.raises(ValueError, match="day"):
        birthday(31, 4)
    assert celebrated_in(LEAP, 2028) == dt.date(2028, 2, 29)
    assert celebrated_in(LEAP, 2027) == dt.date(2027, 2, 28)
    today = dt.date(2026, 12, 25)
    assert next_time(birthday(25, 12), today) == today
    assert next_time(birthday(24, 12), today) == dt.date(2027, 12, 24)


def test_unknown_timezones_are_refused() -> None:
    for name in ("Nowhere", "../etc/passwd", ""):
        with pytest.raises(ValueError, match="unknown_timezone"):
            BirthdayConfig(timezone=name)
    broken = GuildConfig.parse({"birthday": {"enabled": True, "channel_id": 1, "timezone": "X"}})
    assert broken.birthday.enabled is False


async def test_celebrated_once_a_day_on_the_local_clock(
    database: Database, cache: MemoryCache
) -> None:
    services = Services.build(database, cache)
    birthdays = services.birthdays

    async def due(*when: int) -> list[dt.date]:
        found = await birthdays.due(dt.datetime(*when, tzinfo=dt.UTC))  # type: ignore[arg-type]
        return [c.today for c in found if c.guild_id == GUILD.id]

    await services.guilds.register(GUILD)
    assert await due(2026, 5, 17, 23) == []  # off by default
    config = BirthdayConfig(enabled=True, channel_id=1, timezone="Asia/Tokyo", hour=9)
    await services.guilds.update(GUILD.id, modules={"birthday": config})
    assert await due(2026, 5, 16, 23, 59) == []  # 8:59 in Tokyo
    assert await due(2026, 5, 17, 0) == [dt.date(2026, 5, 17)]
    assert await due(2026, 5, 17, 14) == [dt.date(2026, 5, 17)]  # late, but the same day

    (celebration,) = [
        c
        for c in await birthdays.due(dt.datetime(2026, 5, 17, 1, tzinfo=dt.UTC))
        if c.guild_id == GUILD.id
    ]
    assert await birthdays.claim(celebration) is True
    assert await birthdays.claim(celebration) is False
    assert await due(2026, 5, 17, 14) == []
    assert await due(2026, 5, 18, 0) == [dt.date(2026, 5, 18)]
    await services.guilds.mark_left(GUILD.id)
    assert await due(2026, 5, 18, 0) == []


async def test_whose_birthday(database: Database, cache: MemoryCache) -> None:
    services = Services.build(database, cache)
    dates = {70001: birthday(28, 2), 70002: LEAP, 70003: birthday(1, 3), 70004: LEAP}
    for user_id, date in dates.items():
        await services.users.set_birthday(user_id, date)
    await services.users.opt_out(70004)
    mine = set(dates)
    assert await services.birthdays.of_day(dt.date(2027, 2, 28)) & mine == {70001, 70002}
    assert await services.birthdays.of_day(dt.date(2028, 2, 28)) & mine == {70001}
    assert await services.birthdays.of_day(dt.date(2028, 2, 29)) & mine == {70002}

    found = await services.birthdays.upcoming([*mine, 5], dt.date(2027, 3, 1), limit=2)
    assert found == [(70003, dt.date(2027, 3, 1)), (70001, dt.date(2028, 2, 28))]
