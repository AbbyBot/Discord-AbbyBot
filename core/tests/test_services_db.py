"""Service tests against a real PostgreSQL (see conftest.py: skipped without TEST_DATABASE_URL)."""

from datetime import date, timedelta

import pytest
from sqlalchemy import delete, func, select, update

from abbybot_core.cache import MemoryCache
from abbybot_core.db import Database
from abbybot_core.db.models import (
    EventMessage,
    EventMessageType,
    Member,
    MentionCounter,
    User,
)
from abbybot_core.errors import GuildNotRegisteredError, UserOptedOutError
from abbybot_core.guild_config import AutoroleConfig, WelcomeConfig
from abbybot_core.i18n import Locale
from abbybot_core.repositories import GuildInfo, MemberInfo, history
from abbybot_core.services import Actor, MentionReply, Services
from abbybot_core.services.reactions import ReactionService

GUILD = GuildInfo(id=111, name="Test guild", owner_id=999, member_count=3)


@pytest.fixture
def services(database: Database, cache: MemoryCache) -> Services:
    return Services.build(database, cache)


# --- guilds ------------------------------------------------------------------------------------


async def test_register_uses_default_settings(services: Services) -> None:
    settings = await services.guilds.register(GUILD)
    assert settings.guild_id == GUILD.id
    assert settings.locale is Locale.EN
    assert settings.events_enabled is True


async def test_settings_survive_re_registration(services: Services, cache: MemoryCache) -> None:
    await services.guilds.register(GUILD)
    await services.guilds.update(GUILD.id, locale=Locale.ES)
    await services.guilds.update(GUILD.id, events_enabled=False)

    await cache.delete(f"guild:{GUILD.id}:settings")
    settings = await services.guilds.register(GUILD)
    assert settings.locale is Locale.ES
    assert settings.events_enabled is False


async def test_get_settings_is_cached(services: Services, cache: MemoryCache) -> None:
    assert await services.guilds.get_settings(GUILD.id) is None
    await services.guilds.register(GUILD)
    await services.guilds.update(GUILD.id, locale=Locale.ES)
    cached = await cache.get(f"guild:{GUILD.id}:settings")
    assert cached is not None and cached.locale is Locale.ES
    assert await services.guilds.get_settings(GUILD.id) == cached


async def test_left_guilds_are_not_active_until_they_return(services: Services) -> None:
    await services.guilds.register(GUILD)
    await services.guilds.mark_left(GUILD.id)
    assert await services.guilds.get_settings(GUILD.id) is None
    with pytest.raises(GuildNotRegisteredError):
        await services.guilds.update(GUILD.id, locale=Locale.ES)

    assert (await services.guilds.get_or_register(GUILD)).guild_id == GUILD.id


async def test_modules_are_saved_independently(services: Services, cache: MemoryCache) -> None:
    await services.guilds.register(GUILD)
    await services.guilds.update(
        GUILD.id, modules={"welcome": WelcomeConfig(enabled=True, channel_id=2**62)}
    )
    await services.guilds.update(GUILD.id, modules={"autorole": AutoroleConfig(role_ids=[5])})

    await cache.delete(f"guild:{GUILD.id}:settings")
    settings = await services.guilds.register(GUILD)  # re-registering keeps the modules
    assert settings.config.welcome.channel_id == 2**62
    assert settings.config.autorole.role_ids == [5]
    assert settings.config.goodbye.enabled is False


async def test_updates_are_announced(database: Database, cache: MemoryCache) -> None:
    changed: list[int] = []

    class Signals:
        async def guild_changed(self, guild_id: int) -> None:
            changed.append(guild_id)

        async def user_changed(self, user_id: int) -> None:
            changed.append(-user_id)

    services = Services.build(database, cache, signals=Signals())
    await services.guilds.register(GUILD)
    assert changed == []
    await services.guilds.update(GUILD.id, locale=Locale.ES)
    assert changed == [GUILD.id]
    await services.users.opt_out(5)
    assert changed == [GUILD.id, -5]


async def test_active_ids(services: Services) -> None:
    await services.guilds.register(GUILD)
    assert await services.guilds.active_ids([GUILD.id, 222]) == {GUILD.id}
    await services.guilds.mark_left(GUILD.id)
    assert await services.guilds.active_ids([GUILD.id, 222]) == set()


# --- members -----------------------------------------------------------------------------------


async def _active_member_ids(database: Database) -> set[int]:
    async with database.session() as session:
        rows = await session.scalars(
            select(Member.user_id).where(Member.guild_id == GUILD.id, Member.is_active)
        )
        return set(rows)


async def test_sync_guild_upserts_and_deactivates(services: Services, database: Database) -> None:
    members = [
        MemberInfo(user_id=i, username=f"user{i}", display_name=f"User {i}") for i in (1, 2, 3)
    ]
    result = await services.members.sync_guild(GUILD, members)
    assert (result.upserted, result.deactivated) == (3, 0)
    assert await _active_member_ids(database) == {1, 2, 3}

    result = await services.members.sync_guild(GUILD, members[:2])
    assert (result.upserted, result.deactivated) == (2, 1)
    assert await _active_member_ids(database) == {1, 2}


async def test_member_join_leave_and_rename(services: Services, database: Database) -> None:
    await services.guilds.register(GUILD)
    await services.members.member_joined(GUILD.id, MemberInfo(1, "abby", "Abby"))
    await services.members.member_left(GUILD.id, 1)
    assert await _active_member_ids(database) == set()

    await services.members.member_joined(GUILD.id, MemberInfo(1, "abby", "Abigail"))
    assert await _active_member_ids(database) == {1}
    async with database.session() as session:
        name = await session.scalar(
            select(Member.display_name).where(Member.guild_id == GUILD.id, Member.user_id == 1)
        )
        assert name == "Abigail"


# --- mentions ----------------------------------------------------------------------------------


async def _mention(
    services: Services, user_id: int = 7, locale: Locale = Locale.EN
) -> MentionReply:
    reply = await services.mentions.handle_mention(
        GUILD.id, user_id, locale, user_mention=f"<@{user_id}>"
    )
    assert reply is not None
    return reply


async def test_mood_escalates_then_forgives(services: Services) -> None:
    await services.guilds.register(GUILD)
    moods = [(await _mention(services)).mood for _ in range(9)]
    assert moods == [
        *[EventMessageType.MENTION_NORMAL] * 3,
        *[EventMessageType.MENTION_ANGRY] * 4,
        EventMessageType.MENTION_FORGIVE,
        EventMessageType.MENTION_NORMAL,  # counter starts over after forgiving
    ]


async def test_mentions_decay_over_time(services: Services, database: Database) -> None:
    await services.guilds.register(GUILD)
    for _ in range(5):
        await _mention(services)

    async with database.session() as session:
        await session.execute(
            update(MentionCounter).values(last_mention_at=func.now() - timedelta(hours=1))
        )
    reply = await _mention(services, locale=Locale.ES)
    assert reply.mood is EventMessageType.MENTION_NORMAL
    assert reply.text


# --- users and participation -----------------------------------------------------------------


async def test_sync_stores_the_username_on_the_user(services: Services, database: Database) -> None:
    await services.members.sync_guild(GUILD, [MemberInfo(1, "abby", "Abby")])
    async with database.session() as session:
        assert await session.scalar(select(User.username).where(User.id == 1)) == "abby"


async def test_opt_out_erases_data_and_is_respected(services: Services, database: Database) -> None:
    members = [MemberInfo(1, "abby", "Abby"), MemberInfo(2, "kai", "Kai")]
    await services.members.sync_guild(GUILD, members)
    await services.users.set_birthday(1, date(2000, 5, 17))
    await _mention(services, user_id=1)

    await services.users.opt_out(1)
    assert await services.users.participates(1) is False
    async with database.session() as session:
        user = await session.get(User, 1)
        assert user is not None
        assert (user.participates, user.username, user.birthday) == (False, None, None)
        assert user.opted_out_at is not None
        assert await session.scalar(select(func.count()).where(Member.user_id == 1)) == 0
        assert await session.scalar(select(func.count()).where(MentionCounter.user_id == 1)) == 0

    # Nothing is stored or done for them anymore.
    result = await services.members.sync_guild(GUILD, members)
    assert (result.upserted, result.skipped) == (1, 1)
    assert await services.members.member_joined(GUILD.id, members[0]) is False
    assert await services.mentions.handle_mention(GUILD.id, 1, Locale.EN, user_mention="x") is None
    with pytest.raises(UserOptedOutError):
        await services.users.set_birthday(1, date(2000, 5, 17))
    assert await services.users.get_birthday(1) is None
    async with database.session() as session:
        assert await session.scalar(select(User.username).where(User.id == 1)) is None


async def test_opt_in_restores_participation(services: Services, database: Database) -> None:
    await services.users.opt_out(5)
    await services.users.opt_in(5)
    assert await services.users.participates(5) is True
    await services.users.set_birthday(5, date(1999, 1, 2))
    assert await services.users.get_birthday(5) == date(1999, 1, 2)


async def test_unknown_users_participate_by_default(services: Services) -> None:
    assert await services.users.participates(424242) is True


# --- reactions ---------------------------------------------------------------------------------


class _AlwaysReact:
    def random(self) -> float:
        return 0.0


async def test_deleted_message_reactions_respect_participation(database: Database) -> None:
    async with database.session() as session:
        session.add(
            EventMessage(
                type=EventMessageType.MESSAGE_DELETED,
                locale="en",
                message="Saw it, {user_mention}.",
            )
        )
        await session.execute(
            delete(EventMessage).where(
                EventMessage.type == EventMessageType.MESSAGE_DELETED,
                EventMessage.message != "Saw it, {user_mention}.",
            )
        )
    reactions = ReactionService(database, rng=_AlwaysReact())  # type: ignore[arg-type]
    assert await reactions.deleted_message(3, Locale.EN, user_mention="<@3>") == "Saw it, <@3>."

    services = Services.build(database, MemoryCache())
    await services.users.opt_out(3)
    assert await reactions.deleted_message(3, Locale.EN, user_mention="<@3>") is None


async def test_deleted_message_reactions_are_occasional(database: Database) -> None:
    class _NeverReact:
        def random(self) -> float:
            return 0.99

    reactions = ReactionService(database, rng=_NeverReact())  # type: ignore[arg-type]
    assert await reactions.deleted_message(3, Locale.EN, user_mention="<@3>") is None


# --- settings history --------------------------------------------------------------------------

MARIE = Actor(1, "Marie")


async def test_history_keeps_what_changed(services: Services) -> None:
    await services.guilds.register(GUILD)
    welcome = WelcomeConfig(enabled=True, channel_id=2**60)
    await services.guilds.update(
        GUILD.id, locale=Locale.ES, modules={"welcome": welcome}, actor=MARIE
    )
    await services.guilds.update(GUILD.id, modules={"welcome": welcome}, actor=MARIE)  # no change
    await services.guilds.update(GUILD.id, events_enabled=False)  # not made by anyone
    entries = {e.module: e for e in await services.guilds.history(GUILD.id)}
    assert len(entries) == 2
    assert entries["general"].changes == {"locale": ["en", "es"]}
    assert entries["welcome"].changes == {
        "enabled": [False, True],
        "channel_id": [None, str(2**60)],
    }
    assert entries["welcome"].user_name == "Marie"


async def test_history_is_bounded(services: Services, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(history, "KEEP_PER_GUILD", 3)
    await services.guilds.register(GUILD)
    for n in range(6):
        await services.guilds.update(GUILD.id, events_enabled=n % 2 == 1, actor=MARIE)
    entries = await services.guilds.history(GUILD.id)
    assert len(entries) == 3
    assert entries[0].changes == {"events_enabled": [False, True]}


async def test_opting_out_removes_the_name_from_the_history(services: Services) -> None:
    await services.guilds.register(GUILD)
    await services.guilds.update(GUILD.id, events_enabled=False, actor=MARIE)
    await services.users.opt_out(MARIE.id)
    await services.guilds.update(GUILD.id, events_enabled=True, actor=MARIE)
    entries = await services.guilds.history(GUILD.id)
    assert [(e.user_id, e.user_name) for e in entries] == [(None, None)] * 2
