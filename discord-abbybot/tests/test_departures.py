"""Leaving a server from the dashboard."""

from types import SimpleNamespace
from typing import Any

import discord
import pytest

from abbybot_bot.cogs.departures import DeparturesCog, leave_if_blocked
from abbybot_bot.cogs.guild_sync import GuildSync
from abbybot_core.departures import Departure, DepartureRequest
from abbybot_core.guild_config import GuildConfig
from abbybot_core.i18n import Locale
from abbybot_core.services import GuildSettings

OPTED_OUT = 66


class Channel:
    def __init__(self, world: "World", id_: int, *, writable: bool = True, broken: bool = False):
        self.world, self.id, self.writable, self.broken = world, id_, writable, broken

    def permissions_for(self, _: Any) -> discord.Permissions:
        return discord.Permissions.all() if self.writable else discord.Permissions.none()

    async def send(self, **message: Any) -> None:
        if self.broken:
            response: Any = SimpleNamespace(status=403, reason="Forbidden")
            raise discord.Forbidden(response, "no")
        self.world.events.append((self.id, message["embed"]))


class World:
    def __init__(self) -> None:
        self.events: list[Any] = []
        self.system: Channel | None = Channel(self, 1)
        self.channels = [Channel(self, 2), Channel(self, 3)]
        self.config = GuildConfig()
        self.blocked: set[int] = set()
        self.known = True  # in the database
        self.guild, self.bot = self._build()

    def _build(self) -> tuple[Any, Any]:
        async def leave() -> None:
            self.events.append("left")

        async def mark_left(_: int) -> None:
            self.events.append("marked")

        async def get_settings(guild_id: int) -> GuildSettings | None:
            known = GuildSettings(guild_id, Locale.EN, True, self.config)
            return known if self.known else None

        async def participates(id_: int) -> bool:
            return id_ != OPTED_OUT

        async def is_blocked(guild_id: int) -> bool:
            return guild_id in self.blocked

        async def blocked_among(guild_ids: list[int]) -> set[int]:
            return self.blocked & set(guild_ids)

        async def settled(_: int) -> None:
            self.events.append("settled")

        async def sync_guild(*_: Any) -> Any:
            self.events.append("synced")
            return SimpleNamespace(upserted=0, deactivated=0, skipped=0)

        guild = SimpleNamespace(
            id=5,
            name="G",
            me=None,
            owner_id=1,
            member_count=1,
            members=[],
            preferred_locale=discord.Locale.spain_spanish,
            leave=leave,
            get_channel=lambda id_: next((c for c in self.channels if c.id == id_), None),
        )
        services = SimpleNamespace(
            guilds=SimpleNamespace(mark_left=mark_left, get_settings=get_settings),
            users=SimpleNamespace(participates=participates),
            members=SimpleNamespace(sync_guild=sync_guild),
            oversight=SimpleNamespace(
                is_blocked=is_blocked, blocked_among=blocked_among, left=settled
            ),
        )
        bot = SimpleNamespace(
            services=services, guilds=[guild], get_guild=lambda id_: guild if id_ == 5 else None
        )
        return guild, bot

    def ready(self) -> Any:
        self.guild.system_channel, self.guild.text_channels = self.system, self.channels
        return self.bot

    async def ask(self, reason: str | None = None, user_id: int = 7, **options: Any) -> Departure:
        request = DepartureRequest(
            guild_id=5, user_id=user_id, user_name="ma_rie", reason=reason, **options
        )
        return await DeparturesCog(self.ready()).leave(request)


async def test_says_who_and_why_before_leaving() -> None:
    world = World()
    assert await world.ask("Too *loud*") is Departure.LEFT
    (channel, embed), *rest = world.events
    assert channel == 1 and rest == ["left", "marked"]
    assert "<@7> (ma\\_rie) removed me" in embed.description
    assert [f.value for f in embed.fields] == ["Too *loud*"]


async def test_no_reason_and_opted_out() -> None:
    world = World()
    await world.ask(user_id=OPTED_OUT)
    embed = world.events[0][1]
    assert embed.fields == [] and embed.description.startswith("An administrator removed me")
    assert "66" not in embed.description


@pytest.mark.parametrize("system", ["none", "locked", "broken"])
async def test_other_channels_are_tried(system: str) -> None:
    world = World()
    world.system = {
        "none": None,
        "locked": Channel(world, 1, writable=False),
        "broken": Channel(world, 1, broken=True),
    }[system]
    log = {"enabled": True, "channel_id": 3}
    world.config = GuildConfig.model_validate({"log_server": log})
    assert await world.ask() is Departure.LEFT
    assert world.events[0][0] == 3  # the log channel goes before the rest


async def test_leaves_even_if_nobody_can_be_told() -> None:
    world = World()
    world.system, world.channels = None, [Channel(world, 2, writable=False)]
    assert await world.ask() is Departure.LEFT_SILENTLY
    assert world.events == ["left", "marked"]


async def test_the_team_is_not_named() -> None:
    world = World()
    assert await world.ask("Spam", by_team=True) is Departure.LEFT
    embed = world.events[0][1]
    assert embed.description == "The people who run AbbyBot removed me from this server."
    assert [f.value for f in embed.fields] == ["Spam"]
    assert "7" not in str(embed.to_dict()) and "rie" not in str(embed.to_dict())


async def test_the_team_can_ask_for_silence() -> None:
    world = World()
    assert await world.ask(by_team=True, announce=False) is Departure.LEFT_SILENTLY
    assert world.events == ["left", "marked"]


async def test_a_blocked_server_cannot_add_her_back() -> None:
    world = World()
    cog = GuildSync(world.ready())
    await cog.on_guild_join(world.guild)
    assert world.events == ["synced"]
    world.events.clear()
    world.blocked = {5}
    await cog.on_guild_join(world.guild)
    (channel, embed), *rest = world.events
    assert channel == 1 and "do not allow me" in embed.description
    assert rest == ["left", "marked", "settled"]  # and nothing was saved


async def test_servers_blocked_while_the_bot_was_away() -> None:
    world = World()
    cog = DeparturesCog(world.ready())
    await cog.leave_blocked()
    assert world.events == []
    world.blocked = {5, 6}
    await cog.leave_blocked()
    assert world.events[-3:] == ["left", "marked", "settled"]


async def test_an_unknown_server_is_told_in_its_own_language() -> None:
    world = World()
    world.known, world.blocked = False, {5}
    assert await leave_if_blocked(world.ready(), world.guild)
    assert "no me permiten estar" in world.events[0][1].description
