"""The birthday message and /birthday."""

import datetime as dt
from types import SimpleNamespace
from typing import Any

import discord
import pytest

from abbybot_bot.cogs.birthdays import Birthdays
from abbybot_bot.ui.errors import RefusedError
from abbybot_core.deliveries import Delivery
from abbybot_core.guild_config import BirthdayConfig, GuildConfig
from abbybot_core.i18n import Locale
from abbybot_core.services import GuildSettings
from abbybot_core.services.birthdays import Celebration

TODAY = dt.datetime.now(dt.UTC).date()


class World:
    def __init__(self, born_today: set[int], *, here: range = range(100)) -> None:
        self.sent: list[dict[str, Any]] = []
        self.results: list[Any] = []
        self.claimed = False
        self.saved: list[Any] = []
        self.error: Exception | None = None
        config = BirthdayConfig(enabled=True, channel_id=10, embed=False)
        channel = SimpleNamespace(id=10, send=self._send)
        self.guild: Any = SimpleNamespace(
            id=1, name="Home", owner_id=1, member_count=9, unavailable=False
        )
        self.guild.get_channel = {10: channel}.get
        members = {
            id_: SimpleNamespace(
                id=id_, mention=f"<@{id_}>", display_name="x", guild=self.guild, bot=False
            )
            for id_ in here
        }
        self.guild.get_member, self.guild.members = members.get, list(members.values())
        celebration = Celebration(1, Locale.EN, config, TODAY)

        async def due(_: Any) -> list[Celebration]:
            return [] if self.claimed else [celebration]

        async def claim(_: Any) -> bool:
            self.claimed = True
            return True

        async def of_day(_: Any) -> set[int]:
            return born_today

        async def upcoming(ids: list[int], today: dt.date, *, limit: int) -> Any:
            return [(ids[0], today), (ids[1], today + dt.timedelta(days=3))]

        async def record(*result: Any) -> None:
            self.results.append(result)

        async def settings(_: Any) -> GuildSettings:
            return GuildSettings(1, Locale.EN, True, GuildConfig(birthday=config))

        async def set_birthday(*saved: Any) -> None:
            self.saved.append(saved)

        self.bot: Any = SimpleNamespace(
            get_guild=lambda id_: self.guild if id_ == 1 else None,
            deliveries=SimpleNamespace(record=record),
            services=SimpleNamespace(
                birthdays=SimpleNamespace(due=due, claim=claim, of_day=of_day, upcoming=upcoming),
                guilds=SimpleNamespace(get_or_register=settings),
                users=SimpleNamespace(set_birthday=set_birthday),
            ),
        )

    async def _send(self, **message: Any) -> None:
        if self.error:
            raise self.error
        self.sent.append(message)

    async def celebrate(self) -> None:
        await Birthdays(self.bot).celebrate_due(discord.utils.utcnow())

    async def run(self, command: str, *args: Any) -> dict[str, Any]:
        answers: list[dict[str, Any]] = []

        async def send_message(content: str | None = None, **options: Any) -> None:
            answers.append({"content": content, **options})

        interaction: Any = SimpleNamespace(
            client=self.bot,
            guild=self.guild,
            user=SimpleNamespace(id=7),
            response=SimpleNamespace(send_message=send_message),
        )
        cog = Birthdays(self.bot)
        await getattr(cog, command).callback(cog, interaction, *args)
        return answers[0]


async def test_only_members_are_congratulated_and_once() -> None:
    world = World({5, 6, 999})  # 999 is not in this server
    await world.celebrate()
    await world.celebrate()
    assert [m["content"].split("!")[0] for m in world.sent] == [
        "Happy birthday, <@5>",
        "Happy birthday, <@6>",
    ]
    assert world.sent[0]["allowed_mentions"].users[0].id == 5
    assert world.results == [(1, "birthday", Delivery.SENT)]


async def test_nobody_today() -> None:
    world = World(set())
    await world.celebrate()
    assert world.claimed and world.sent == [] and world.results == []


async def test_many_on_the_same_day() -> None:
    world = World(set(range(13)))
    await world.celebrate()
    assert len(world.sent) == 11
    assert world.sent[-1]["content"] == "And happy birthday also to <@10>, <@11>, <@12>!"


async def test_failures_are_reported() -> None:
    world = World({5, 6})
    response: Any = SimpleNamespace(status=403, reason="Forbidden")
    world.error = discord.Forbidden(response, "no")
    await world.celebrate()
    assert world.results == [(1, "birthday", Delivery.FORBIDDEN)]


async def test_commands() -> None:
    world = World(set())
    answer = await world.run("set", 29, SimpleNamespace(value=2))
    assert world.saved == [(7, dt.date(2000, 2, 29))]
    assert "**February 29**" in answer["content"] and answer["ephemeral"]
    with pytest.raises(RefusedError):
        await world.run("set", 31, SimpleNamespace(value=4))
    await world.run("remove")
    assert world.saved[1:] == [(7, None)]
    text = (await world.run("upcoming"))["embed"].description
    assert "<@0> (today!)" in text and "<@1> (in 3 days)" in text
