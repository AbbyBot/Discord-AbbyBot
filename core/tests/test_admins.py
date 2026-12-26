import pytest

from abbybot_core import manage_admins
from abbybot_core.cache import MemoryCache
from abbybot_core.db import Database
from abbybot_core.guild_config import GoodbyeConfig, WelcomeConfig
from abbybot_core.passwords import hash_password, verify_password
from abbybot_core.repositories import GuildInfo
from abbybot_core.services import AdminService, OperationsService, Services

KITA = 170000000000000001
PASSWORD = "contraseña muy larga"


def test_passwords() -> None:
    stored = hash_password(PASSWORD)
    assert PASSWORD not in stored and len(stored) <= 255
    assert stored != hash_password(PASSWORD)  # salted
    assert verify_password(PASSWORD, stored)
    assert not verify_password(PASSWORD + " ", stored)


@pytest.mark.parametrize("text", ["", "abc", "123", "9" * 20, "17000000000000000a", "¹" * 18])
def test_wrong_user_ids(text: str) -> None:
    with pytest.raises(ValueError, match="Discord user ID"):
        manage_admins.parse_user_id(text)


def test_what_the_script_accepts() -> None:
    assert manage_admins.parse_user_id(str(KITA)) == KITA
    assert manage_admins.parse_email("kita@example.com") == "kita@example.com"
    for wrong in ("kita", "kita@example", "a b@example.com"):
        with pytest.raises(ValueError, match="email"):
            manage_admins.parse_email(wrong)
    with pytest.raises(ValueError, match="12"):
        manage_admins.parse_password("short")


async def test_accounts(database: Database) -> None:
    admins = AdminService(database)
    assert not await admins.check_password(KITA, PASSWORD)
    await admins.save(KITA, "kita@example.com", PASSWORD)
    before = await admins.get(KITA)
    assert before is not None and before.last_login_at is None
    assert not await admins.check_password(KITA, "another one")
    assert await admins.check_password(KITA, PASSWORD)

    await admins.save(KITA, "ikuyo@example.com", "una nueva contraseña")
    (after,) = [a for a in await admins.all() if a.user_id == KITA]
    assert after.email == "ikuyo@example.com" and after.last_login_at is not None
    assert after.stamp != before.stamp
    assert not await admins.check_password(KITA, PASSWORD)

    assert await admins.remove(KITA) and not await admins.remove(KITA)
    assert await admins.get(KITA) is None


async def test_operations(database: Database, cache: MemoryCache) -> None:
    guilds, operations = Services.build(database, cache).guilds, OperationsService(database)
    before = await operations.totals()
    for id_, name, members in ((KITA, "100% Kessoku", 30), (KITA + 1, "Starry", 20)):
        await guilds.register(GuildInfo(id_, name, KITA + 9, members))
    await guilds.update(
        KITA,
        modules={
            "welcome": WelcomeConfig(dm_enabled=True),
            "goodbye": GoodbyeConfig(enabled=True, channel_id=1),
        },
    )
    after = await operations.totals()
    assert (after.servers, after.members) == (before.servers + 2, before.members + 50)
    assert after.joined_lately == before.joined_lately + 2

    total, found = await operations.servers(search=str(KITA + 9))  # the owner
    assert total == 2 and [s.members for s in found] == [30, 20]
    assert found[0].modules == ["welcome", "goodbye", "moderation"]
    assert [s.id for s in (await operations.servers(search="0% kess"))[1]] == [KITA]
    assert (await operations.servers(search="_starry_"))[0] == 0  # not a pattern

    await guilds.mark_left(KITA + 1)
    assert (await operations.servers(search=str(KITA + 9)))[0] == 1
    (gone,) = (await operations.servers(search=str(KITA + 1), left=True))[1]
    assert gone.left_at is not None
