"""Greetings and logs, driven with lightweight stand-ins for the Discord objects."""

import datetime as dt
from types import SimpleNamespace
from typing import Any

import discord
import pytest

from abbybot_bot.cogs.greetings import Greetings
from abbybot_bot.cogs.logs import SERVER_ACTIONS, Logs
from abbybot_bot.cogs.samples import Samples
from abbybot_core.deliveries import Delivery
from abbybot_core.guild_config import (
    AutoroleConfig,
    GoodbyeConfig,
    GuildConfig,
    LogCategory,
    LogConfig,
    LogEvent,
    WelcomeConfig,
)
from abbybot_core.i18n import Locale, messages
from abbybot_core.samples import SampleKind, SampleRequest
from abbybot_core.services import GuildSettings

NOW = discord.utils.utcnow()
OPTED_OUT = 66


class FakeChannel:
    def __init__(self, id_: int) -> None:
        self.id = id_
        self.category_id = 900
        self.sent: list[dict[str, Any]] = []

    async def send(self, **message: Any) -> None:
        self.sent.append(message)


class FakeRole:
    def __init__(self, id_: int, position: int, managed: bool = False) -> None:
        self.id, self.position, self.managed = id_, position, managed
        self.mention = f"<@&{id_}>"

    def __lt__(self, other: "FakeRole") -> bool:
        return self.position < other.position


class World:
    """One guild with a channel (10), some roles and the given configuration."""

    def __init__(self, config: GuildConfig) -> None:
        self.channel = FakeChannel(10)
        self.roles = {1: FakeRole(1, 1), 2: FakeRole(2, 2, managed=True), 3: FakeRole(3, 99)}
        me = SimpleNamespace(
            guild_permissions=SimpleNamespace(manage_roles=True), top_role=FakeRole(50, 50)
        )
        channels = {10: self.channel}
        self.guild: Any = SimpleNamespace(
            id=1,
            name="Home",
            owner_id=1,
            member_count=5,
            me=me,
            get_channel=channels.get,
            get_channel_or_thread=channels.get,
            get_role=self.roles.get,
        )

        async def settings(_: Any) -> GuildSettings:
            return GuildSettings(1, Locale.EN, True, config)

        async def participates(user_id: int) -> bool:
            return user_id != OPTED_OUT

        self.results: dict[str, Delivery] = {}

        async def record(guild_id: int, module: str, result: Delivery) -> None:
            self.results[module] = result

        async def get_settings(_: int) -> GuildSettings:
            return await settings(None)

        self.bot: Any = SimpleNamespace(
            deliveries=SimpleNamespace(record=record),
            user=SimpleNamespace(id=999),
            get_guild=lambda _: self.guild,
            services=SimpleNamespace(
                guilds=SimpleNamespace(get_or_register=settings, get_settings=get_settings),
                users=SimpleNamespace(participates=participates),
            ),
        )

    def member(self, id_: int = 7, **extra: Any) -> Any:
        member = SimpleNamespace(
            id=id_,
            name="abby",
            display_name="Abby",
            mention=f"<@{id_}>",
            bot=False,
            pending=False,
            nick=None,
            premium_since=None,
            guild=self.guild,
            created_at=NOW,
            joined_at=NOW,
            roles=[FakeRole(1, 0)],
            display_avatar=SimpleNamespace(url="https://example.com/a.png"),
            given=[],
            dms=[],
        )

        async def add_roles(*roles: Any, reason: str) -> None:
            member.given.extend(role.id for role in roles)

        async def send(**message: Any) -> None:
            member.dms.append(message)

        member.add_roles, member.send = add_roles, send
        for name, value in extra.items():
            setattr(member, name, value)
        return member


def log_world(category: LogCategory, **options: Any) -> World:
    config = LogConfig(enabled=True, channel_id=10, **options)
    return World(GuildConfig(**{f"log_{category.value}": config}))


def fields(message: dict[str, Any]) -> dict[str, str]:
    return {field.name: field.value for field in message["embeds"][0].fields}


async def titles(world: World, cog: Logs) -> list[str | None]:
    await cog.outbox.flush()
    return [embed.title for message in world.channel.sent for embed in message["embeds"]]


# --- greetings -----------------------------------------------------------------------------------


async def test_welcome_message_dm_and_roles() -> None:
    world = World(
        GuildConfig(
            welcome=WelcomeConfig(
                enabled=True, channel_id=10, message="Hey {user_name}", embed=False, dm_enabled=True
            ),
            autorole=AutoroleConfig(enabled=True, role_ids=[1, 2, 3, 4]),
        )
    )
    member = world.member()
    await Greetings(world.bot).on_member_join(member)
    assert world.channel.sent[0]["content"] == "Hey Abby"
    assert world.channel.sent[0]["allowed_mentions"].everyone is False
    assert "Home" in member.dms[0]["content"]
    assert world.results == {"welcome": Delivery.SENT, "autorole": Delivery.SENT}
    assert member.given == [1]  # not managed roles, roles above the bot or deleted ones


async def test_roles_wait_for_the_rules_screening() -> None:
    world = World(GuildConfig(autorole=AutoroleConfig(enabled=True, role_ids=[1])))
    member = world.member(pending=True)
    cog = Greetings(world.bot)
    await cog.on_member_join(member)
    assert member.given == []
    accepted = world.member()
    await cog.on_member_update(member, accepted)
    assert accepted.given == [1]


async def test_opted_out_members_are_not_greeted() -> None:
    channel_module = {"enabled": True, "channel_id": 10}
    world = World(
        GuildConfig(
            welcome=WelcomeConfig(**channel_module, dm_enabled=True),
            goodbye=GoodbyeConfig(**channel_module),
            autorole=AutoroleConfig(enabled=True, role_ids=[1]),
        )
    )
    member = world.member(OPTED_OUT)
    cog = Greetings(world.bot)
    await cog.on_member_join(member)
    await cog.on_member_remove(member)
    assert (world.channel.sent, member.dms, member.given) == ([], [], [])


async def test_deleted_channel_is_ignored() -> None:
    world = World(GuildConfig(goodbye=GoodbyeConfig(enabled=True, channel_id=404)))
    await Greetings(world.bot).on_member_remove(world.member())
    assert world.channel.sent == []
    assert world.results == {"goodbye": Delivery.CHANNEL_MISSING}


async def test_a_raid_is_summed_up() -> None:
    world = World(
        GuildConfig(
            welcome=WelcomeConfig(enabled=True, channel_id=10, dm_enabled=True),
            autorole=AutoroleConfig(enabled=True, role_ids=[1]),
        )
    )
    cog = Greetings(world.bot)
    members = [world.member(100 + n) for n in range(40)]
    for member in members:
        await cog.on_member_join(member)
    assert len(world.channel.sent) == 5
    assert sum(len(member.dms) for member in members) == 5
    assert all(member.given == [1] for member in members)
    await cog.gate.flush()
    assert len(world.channel.sent) == 6
    assert "**35**" in world.channel.sent[-1]["content"]


# --- logs ----------------------------------------------------------------------------------------


def audit_entry(world: World, action: discord.AuditLogAction, **extra: Any) -> Any:
    values: dict[str, Any] = {
        "action": action,
        "guild": world.guild,
        "user": SimpleNamespace(id=5, name="mod"),
        "target": SimpleNamespace(id=OPTED_OUT, name="troll"),
        "reason": None,
        "before": discord.AuditLogDiff(),
        "after": discord.AuditLogDiff(),
    }
    return SimpleNamespace(**(values | extra))


async def test_moderation_is_logged_even_for_opted_out_users() -> None:
    world = log_world(LogCategory.MODERATION)
    entry = audit_entry(world, discord.AuditLogAction.ban, reason="spam")
    await Logs(world.bot).on_audit_log_entry_create(entry)
    shown = fields(world.channel.sent[0])
    assert "troll" in shown["User"] and "mod" in shown["Moderator"]
    assert shown["Reason"] == "spam"


@pytest.mark.parametrize(
    ("until", "title"),
    [(NOW + dt.timedelta(hours=1), "Member timed out"), (None, "Timeout removed")],
)
async def test_timeouts(until: dt.datetime | None, title: str) -> None:
    world = log_world(LogCategory.MODERATION)
    after: Any = discord.AuditLogDiff()
    after.timed_out_until = until
    entry = audit_entry(world, discord.AuditLogAction.member_update, after=after)
    await Logs(world.bot).on_audit_log_entry_create(entry)
    assert world.channel.sent[0]["embeds"][0].title == title


async def test_server_change_hides_an_opted_out_author() -> None:
    world = log_world(LogCategory.SERVER)
    before: Any = discord.AuditLogDiff()
    before.name = "old-name"
    after: Any = discord.AuditLogDiff()
    after.name = "new-name"
    entry = audit_entry(
        world,
        discord.AuditLogAction.channel_update,
        user=SimpleNamespace(id=OPTED_OUT, name="x"),
        target=discord.Object(3),
        before=before,
        after=after,
    )
    await Logs(world.bot).on_audit_log_entry_create(entry)
    shown = fields(world.channel.sent[0])
    assert "Changed by" not in shown
    assert "old-name → new-name" in shown["Changes"]


async def test_member_changes() -> None:
    world = log_world(LogCategory.MEMBERS)
    cog = Logs(world.bot)
    before, after = world.member(), world.member(nick="Abs", premium_since=NOW)
    before.roles = after.roles = [world.roles[1]]
    await cog.on_member_update(before, after)
    assert await titles(world, cog) == ["Nickname changed", "Server boosted"]

    world.channel.sent.clear()
    await cog.on_member_join(world.member(OPTED_OUT))
    assert world.channel.sent == []


async def test_only_selected_events_are_logged() -> None:
    world = log_world(LogCategory.MEMBERS, events=[LogEvent.MEMBER_LEAVE])
    cog = Logs(world.bot)
    await cog.on_member_join(world.member())
    assert world.channel.sent == []
    await cog.on_member_remove(world.member())
    assert len(world.channel.sent) == 1


def deletion(author_id: int | None) -> Any:
    cached = None
    if author_id is not None:
        cached = SimpleNamespace(author=SimpleNamespace(id=author_id, name="abby", bot=False))
    return SimpleNamespace(guild_id=1, channel_id=10, message_id=2**60, cached_message=cached)


async def test_deleted_messages() -> None:
    world = log_world(LogCategory.MESSAGES)
    cog = Logs(world.bot)
    await cog.on_raw_message_delete(deletion(OPTED_OUT))
    assert world.channel.sent == []
    await cog.on_raw_message_delete(deletion(7))
    await cog.on_raw_message_delete(deletion(None))
    await cog.outbox.flush()
    known, unknown = map(fields, world.channel.sent)
    assert "abby" in known["User"] and "User" not in unknown


@pytest.mark.parametrize("ignored", [10, 900])  # the channel itself, or its category
async def test_ignored_channels(ignored: int) -> None:
    world = log_world(LogCategory.MESSAGES, ignored_channel_ids=[ignored])
    await Logs(world.bot).on_raw_message_delete(deletion(7))
    assert world.channel.sent == []


async def test_link_previews_are_not_edits() -> None:
    world = log_world(LogCategory.MESSAGES)
    cog = Logs(world.bot)
    message = SimpleNamespace(
        guild=world.guild,
        author=world.member(),
        channel=world.channel,
        edited_at=NOW,
        jump_url="https://discord.com/x",
    )
    payload: Any = SimpleNamespace(message=message, cached_message=SimpleNamespace(edited_at=NOW))
    await cog.on_raw_message_edit(payload)
    assert world.channel.sent == []
    payload.cached_message.edited_at = None
    await cog.on_raw_message_edit(payload)
    assert len(world.channel.sent) == 1


async def test_voice_moves() -> None:
    world = log_world(LogCategory.VOICE)
    cog = Logs(world.bot)
    here: Any = SimpleNamespace(channel=FakeChannel(20))
    there: Any = SimpleNamespace(channel=FakeChannel(21))
    nowhere: Any = SimpleNamespace(channel=None)
    for before, after in ((nowhere, here), (here, here), (here, there), (there, nowhere)):
        await cog.on_voice_state_update(world.member(), before, after)
    assert await titles(world, cog) == [
        "Joined a voice channel",
        "Moved to another voice channel",
        "Left a voice channel",
    ]


async def test_many_logs_are_grouped_without_losing_any() -> None:
    world = log_world(LogCategory.MEMBERS)
    cog = Logs(world.bot)
    for n in range(25):
        await cog.on_member_join(world.member(100 + n))
    assert len(world.channel.sent) == 1
    assert len(await titles(world, cog)) == 25
    assert [len(message["embeds"]) for message in world.channel.sent] == [1, 10, 10, 4]


# --- delivery problems and test messages ---------------------------------------------------------


async def test_roles_abbybot_cannot_give_are_reported() -> None:
    world = World(GuildConfig(autorole=AutoroleConfig(enabled=True, role_ids=[3])))
    await Greetings(world.bot).on_member_join(world.member())
    assert world.results == {"autorole": Delivery.ROLES_FORBIDDEN}


async def test_logs_report_where_they_came_from() -> None:
    world = log_world(LogCategory.VOICE)
    world.channel.send = forbidden  # type: ignore[method-assign]
    here: Any = SimpleNamespace(channel=FakeChannel(20))
    await Logs(world.bot).on_voice_state_update(
        world.member(),
        SimpleNamespace(channel=None),
        here,  # type: ignore[arg-type]
    )
    assert world.results == {"log_voice": Delivery.FORBIDDEN}


async def forbidden(**_: Any) -> None:
    response: Any = SimpleNamespace(status=403, reason="Forbidden")
    raise discord.Forbidden(response, "Missing Access")


def sample(world: World, kind: SampleKind, config: Any) -> SampleRequest:
    member = world.member()
    world.guild.get_member = {member.id: member}.get
    return SampleRequest(
        id="x",
        guild_id=1,
        user_id=member.id,
        kind=kind,
        locale=Locale.ES,
        config=config.model_dump(mode="json"),
    )


async def test_samples_look_like_the_real_message() -> None:
    config = WelcomeConfig(enabled=True, channel_id=10, message="Hey {user_name}", embed=False)
    world = World(GuildConfig(welcome=config))
    request = sample(world, SampleKind.WELCOME, config)
    assert await Samples(world.bot).send(request) is Delivery.SENT
    assert world.channel.sent[0]["content"] == "Hey Abby"
    assert world.results == {"welcome": Delivery.SENT}


async def test_samples_of_unsaved_channels_are_not_recorded() -> None:
    world = World(GuildConfig(goodbye=GoodbyeConfig(enabled=True, channel_id=10)))
    request = sample(world, SampleKind.GOODBYE, GoodbyeConfig(enabled=True, channel_id=404))
    assert await Samples(world.bot).send(request) is Delivery.CHANNEL_MISSING
    assert world.results == {}


@pytest.mark.parametrize("category", list(LogCategory))
async def test_log_samples(category: LogCategory) -> None:
    world = log_world(category)
    config = LogConfig(enabled=True, channel_id=10)
    request = sample(world, SampleKind(f"log_{category.value}"), config)
    assert await Samples(world.bot).send(request) is Delivery.SENT
    assert world.channel.sent[0]["embed"].title == "Mensaje de prueba"


def test_every_log_title_is_translated() -> None:
    titles = {title for _, title in SERVER_ACTIONS.values()} | {"moderation_timeout_removed"}
    titles |= {
        event.value.replace(".", "_")
        for event in LogEvent
        if event.category is not LogCategory.SERVER
    }
    for locale in Locale:
        assert {f"logs.title.{title}" for title in titles} <= set(messages(locale))
