"""Service tests against a real PostgreSQL (see conftest.py: skipped without TEST_DATABASE_URL)."""

from datetime import timedelta

import pytest
from sqlalchemy import delete, func, select, update

from abbybot_core.cache import MemoryCache
from abbybot_core.db import Database
from abbybot_core.db.models import (
    Dialogue,
    DialogueCategory,
    DialogueTopic,
    EventMessageType,
    Member,
    MentionCounter,
)
from abbybot_core.errors import GuildNotRegisteredError
from abbybot_core.i18n import Locale
from abbybot_core.repositories import GuildInfo, MemberInfo
from abbybot_core.services import Services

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
    await services.guilds.set_locale(GUILD.id, Locale.ES)
    await services.guilds.set_events_enabled(GUILD.id, False)

    await cache.delete(f"guild:{GUILD.id}:settings")
    settings = await services.guilds.register(GUILD)
    assert settings.locale is Locale.ES
    assert settings.events_enabled is False


async def test_get_settings_is_cached(services: Services, cache: MemoryCache) -> None:
    assert await services.guilds.get_settings(GUILD.id) is None
    await services.guilds.register(GUILD)
    await services.guilds.set_locale(GUILD.id, Locale.ES)
    cached = await cache.get(f"guild:{GUILD.id}:settings")
    assert cached is not None and cached.locale is Locale.ES
    assert await services.guilds.get_settings(GUILD.id) == cached


async def test_left_guilds_are_not_active_until_they_return(services: Services) -> None:
    await services.guilds.register(GUILD)
    await services.guilds.mark_left(GUILD.id)
    assert await services.guilds.get_settings(GUILD.id) is None
    with pytest.raises(GuildNotRegisteredError):
        await services.guilds.set_locale(GUILD.id, Locale.ES)

    assert (await services.guilds.get_or_register(GUILD)).guild_id == GUILD.id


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
        assert await session.scalar(select(Member.display_name)) == "Abigail"


# --- mentions ----------------------------------------------------------------------------------


async def test_mood_escalates_then_forgives(services: Services) -> None:
    await services.guilds.register(GUILD)
    moods = [
        (await services.mentions.handle_mention(GUILD.id, 7, Locale.EN, user_mention="<@7>")).mood
        for _ in range(9)
    ]
    assert moods == [
        *[EventMessageType.MENTION_NORMAL] * 3,
        *[EventMessageType.MENTION_ANGRY] * 4,
        EventMessageType.MENTION_FORGIVE,
        EventMessageType.MENTION_NORMAL,  # counter starts over after forgiving
    ]


async def test_mentions_decay_over_time(services: Services, database: Database) -> None:
    await services.guilds.register(GUILD)
    for _ in range(5):
        await services.mentions.handle_mention(GUILD.id, 7, Locale.EN, user_mention="<@7>")

    async with database.session() as session:
        await session.execute(
            update(MentionCounter).values(last_mention_at=func.now() - timedelta(hours=1))
        )
    reply = await services.mentions.handle_mention(GUILD.id, 7, Locale.ES, user_mention="<@7>")
    assert reply.mood is EventMessageType.MENTION_NORMAL
    assert reply.text


# --- dialogues ---------------------------------------------------------------------------------


async def test_dialogue_falls_back_to_english(services: Services, database: Database) -> None:
    topic = DialogueTopic.ABOUT_HER
    async with database.session() as session:
        await session.merge(DialogueCategory(slug=topic.value))
        await session.execute(delete(Dialogue).where(Dialogue.category == topic.value))

    assert await services.dialogues.random_dialogue(topic, Locale.ES) is None

    async with database.session() as session:
        session.add(Dialogue(category=topic.value, locale="en", message="I build my own gear."))

    assert await services.dialogues.random_dialogue(topic, Locale.ES) == "I build my own gear."
