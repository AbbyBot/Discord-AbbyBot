"""Leaving a server from the dashboard."""

from types import SimpleNamespace
from typing import Any

import discord
import pytest

from abbybot_bot.cogs.departures import DeparturesCog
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

    async def ask(self, reason: str | None = None, user_id: int = 7) -> Departure:
        async def leave() -> None:
            self.events.append("left")

        async def mark_left(_: int) -> None:
            self.events.append("marked")

        async def get_settings(guild_id: int) -> GuildSettings:
            return GuildSettings(guild_id, Locale.EN, True, self.config)

        async def participates(id_: int) -> bool:
            return id_ != OPTED_OUT

        guild = SimpleNamespace(
            id=5,
            name="G",
            me=None,
            system_channel=self.system,
            text_channels=self.channels,
            leave=leave,
            get_channel=lambda id_: next((c for c in self.channels if c.id == id_), None),
        )
        guilds = SimpleNamespace(mark_left=mark_left, get_settings=get_settings)
        services = SimpleNamespace(guilds=guilds, users=SimpleNamespace(participates=participates))
        bot: Any = SimpleNamespace(
            services=services, get_guild=lambda id_: guild if id_ == 5 else None
        )
        request = DepartureRequest(guild_id=5, user_id=user_id, user_name="ma_rie", reason=reason)
        return await DeparturesCog(bot).leave(request)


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
