from abbybot_core.cache import MemoryCache
from abbybot_core.db import Database
from abbybot_core.guild_config import ModerationConfig, Penalty
from abbybot_core.repositories import GuildInfo
from abbybot_core.services import Actor, Services

RYO, NIJIKA = Actor(70001, "ryo"), Actor(70002, "nijika")
MOD = Actor(70003, "mod")


async def test_warnings(database: Database, cache: MemoryCache) -> None:
    services = Services.build(database, cache)
    for guild_id in (90001, 90002):
        await services.guilds.register(GuildInfo(guild_id, "G", 1, 1))
    warnings = services.warnings
    assert await warnings.warn(90001, RYO, MOD, "spam") == 1
    assert await warnings.warn(90001, RYO, MOD, None) == 2
    assert await warnings.warn(90001, NIJIKA, MOD, None) == 1
    assert await warnings.warn(90002, RYO, MOD, None) == 1  # each server has its own

    newest, oldest = await warnings.latest(90001, RYO.id)
    assert (newest.reason, oldest.reason) == (None, "spam")
    assert len(await warnings.latest(90001)) == 3

    assert await warnings.remove(90002, oldest.id) is None  # another server cannot
    removed = await warnings.remove(90001, oldest.id)
    assert removed is not None and removed.user_name == "ryo"
    assert await warnings.count(90001, RYO.id) == 1


async def test_opting_out_keeps_received_warnings(database: Database, cache: MemoryCache) -> None:
    services = Services.build(database, cache)
    await services.guilds.register(GuildInfo(90001, "G", 1, 1))
    await services.warnings.warn(90001, RYO, MOD, "spam")
    await services.users.opt_out(RYO.id)
    assert await services.warnings.count(90001, RYO.id) == 1
    await services.users.opt_out(MOD.id)
    (warning,) = await services.warnings.latest(90001)
    assert (warning.moderator_id, warning.moderator_name) == (None, None)


def test_penalties() -> None:
    assert ModerationConfig().penalty(20) is None
    config = ModerationConfig(timeout_at=2, ban_at=4)
    assert [config.penalty(n) for n in range(1, 6)] == [
        None,
        Penalty.TIMEOUT,
        Penalty.TIMEOUT,
        Penalty.BAN,
        Penalty.BAN,
    ]
