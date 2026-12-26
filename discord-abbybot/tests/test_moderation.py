"""Moderation commands, with stand-ins for the Discord objects."""

import datetime as dt
from types import SimpleNamespace
from typing import Any

import discord
import pytest

from abbybot_bot.cogs.moderation import Moderation
from abbybot_bot.ui.audit import read_reason, signed_reason
from abbybot_bot.ui.errors import RefusedError
from abbybot_core.guild_config import GuildConfig, ModerationConfig
from abbybot_core.i18n import Locale
from abbybot_core.services import GuildSettings

OWNER, MOD, MEMBER, BOT, OPTED_OUT = (10**17 + n for n in range(5))
ALL = discord.Permissions.all()


class Member(discord.Member):
    """Skips discord.py's constructor, but is still a Member for ``isinstance``."""

    def __init__(self, world: "World", id_: int, rank: int, **options: Any) -> None:
        self.__dict__["_test"] = {"id": id_, "rank": rank, "admin": False, "bot": False} | options
        self.world = world
        self.guild = world.guild

    id = property(lambda self: self._test["id"])  # type: ignore[assignment]
    name = property(lambda self: f"user{self.id % 10}")  # type: ignore[assignment]
    mention = property(lambda self: f"<@{self.id}>")
    bot = property(lambda self: self._test["bot"])  # type: ignore[assignment]
    top_role = property(lambda self: self._test["rank"])
    guild_permissions = property(
        lambda self: discord.Permissions(administrator=self._test["admin"])
    )

    async def send(self, *_: Any, **message: Any) -> Any:
        self.world.did.append(("dm", message["embed"].description))

    async def timeout(self, until: Any, *, reason: Any = None) -> None:
        self.world.did.append(("timeout", until, reason))

    async def kick(self, *, reason: Any = None) -> None:
        self.world.did.append(("kick", reason))

    async def ban(self, **options: Any) -> None:
        self.world.did.append(("ban", options["reason"]))


class World:
    def __init__(self, **config: Any) -> None:
        self.did: list[Any] = []
        self.warned = 0
        self.channel: Any = None
        self.settings = GuildSettings(
            1, Locale.EN, True, GuildConfig(moderation=ModerationConfig(**config))
        )
        self.guild: Any = SimpleNamespace(
            id=1, name="Home", owner_id=OWNER, member_count=4, ban=self._ban, unban=self._unban
        )
        self.guild.me = Member(self, BOT, 50)

    def member(self, id_: int = MEMBER, rank: int = 1, **options: Any) -> Member:
        return Member(self, id_, rank, **options)

    async def _ban(self, user: Any, **options: Any) -> None:
        self.did.append(("ban", user.id, options["reason"], options["delete_message_seconds"]))

    async def _unban(self, user: Any, **_: Any) -> None:
        response: Any = SimpleNamespace(status=404, reason="Not Found")
        raise discord.NotFound(response, "Unknown Ban")

    async def run(self, command: str, *args: Any, user: Any = None, can: Any = ALL) -> str:
        """Returns the answer to the moderator."""
        answers: list[str] = []

        async def settings(_: Any) -> GuildSettings:
            return self.settings

        async def participates(id_: int) -> bool:
            return id_ != OPTED_OUT

        async def warn(*_: Any) -> int:
            self.warned += 1
            return self.warned

        async def defer(*, ephemeral: bool) -> None:
            assert ephemeral

        async def send(text: str, *, ephemeral: bool) -> None:
            assert ephemeral
            answers.append(text)

        services = SimpleNamespace(
            guilds=SimpleNamespace(get_or_register=settings),
            users=SimpleNamespace(participates=participates),
            warnings=SimpleNamespace(warn=warn),
        )
        bot: Any = SimpleNamespace(
            services=services, dispatch=lambda name, *_: self.did.append(("event", name))
        )
        interaction: Any = SimpleNamespace(
            client=bot,
            guild=self.guild,
            user=user or self.member(MOD, rank=10),
            app_permissions=can,
            channel=self.channel,
            created_at=None,
            response=SimpleNamespace(defer=defer),
            followup=SimpleNamespace(send=send),
        )
        cog = Moderation(bot)
        await getattr(cog, command).callback(cog, interaction, *args)
        return answers[0]

    async def refused(self, *args: Any, **options: Any) -> str:
        with pytest.raises(RefusedError) as caught:
            await self.run(*args, **options)
        assert self.did == []
        return caught.value.key.removeprefix("moderation.refused.")


SIGNED = f"user1 ({MOD})"


async def test_kick_tells_the_member_first() -> None:
    world = World()
    answer = await world.run("kick", world.member(), "spam")
    assert world.did == [
        ("dm", "You were kicked from **Home**."),
        ("kick", f"{SIGNED}: spam"),
    ]
    assert answer == f"<@{MEMBER}> was kicked."


async def test_who_is_not_told() -> None:
    world = World(notify=False)
    assert "privately" not in await world.run("kick", world.member())
    world = World()
    assert "could not tell" in await world.run("kick", world.member(OPTED_OUT))
    assert world.did == [("kick", SIGNED)]


@pytest.mark.parametrize(
    ("target", "why"),
    [
        ({"id_": MOD}, "self"),
        ({"id_": BOT}, "abbybot"),
        ({"id_": OWNER}, "owner"),
        ({"rank": 10}, "same_role"),
        ({"rank": 11}, "same_role"),
    ],
)
@pytest.mark.parametrize("command", ["warn", "kick", "ban", "timeout"])
async def test_hierarchy(command: str, target: dict[str, int], why: str) -> None:
    world = World()
    extra = [SimpleNamespace(value=60)] if command == "timeout" else []
    assert await world.refused(command, world.member(**target), *extra) == why


async def test_the_owner_can_but_not_above_abbybot() -> None:
    world = World()
    owner = world.member(OWNER, rank=0)
    await world.run("kick", world.member(rank=49), user=owner)
    assert world.did[-1][0] == "kick"
    world = World()
    assert await world.refused("kick", world.member(rank=50), user=owner) == "above_abbybot"


async def test_refusals() -> None:
    world, minutes = World(), SimpleNamespace(value=60)
    assert await world.refused("timeout", world.member(admin=True), minutes) == "administrator"
    assert await world.refused("warn", world.member(bot=True)) == "bot"
    none = discord.Permissions.none()
    assert await world.refused("ban", world.member(), can=none) == "permission"
    assert await world.refused("unban", SimpleNamespace(id=5, mention="")) == "not_banned"
    assert await World(enabled=False).refused("kick", world.member()) == "disabled"
    strict = World(require_reason=True)
    assert await strict.refused("kick", world.member(), " ") == "no_reason"


async def test_ban_someone_who_is_not_here() -> None:
    world = World()
    stranger = SimpleNamespace(id=5, mention="<@5>")
    answer = await world.run("ban", stranger, None, SimpleNamespace(value=60))
    assert world.did == [("ban", 5, SIGNED, 3600)]
    assert answer == "<@5> was banned."


async def test_automatic_penalties() -> None:
    world = World(timeout_at=2, timeout_minutes=10, ban_at=3, notify=False)
    await world.run("warn", world.member())
    assert world.did == [("event", "member_warned")]
    answer = await world.run("warn", world.member())
    assert world.did[-1] == (
        "timeout",
        dt.timedelta(minutes=10),
        f"{SIGNED}: Reached 2 warnings",
    )
    assert "Total: **2**" in answer and "10 minutes" in answer
    await world.run("warn", world.member())
    assert world.did[-1][0] == "ban"


async def test_the_warning_stays_when_the_penalty_fails() -> None:
    world = World(kick_at=1, notify=False)
    answer = await world.run("warn", world.member(rank=5), can=discord.Permissions.none())
    assert world.warned == 1 and "was not applied" in answer and "Kick Members" in answer
    assert world.did == [("event", "member_warned")]


class History:
    """A channel with these messages, newest first."""

    def __init__(self, *messages: Any) -> None:
        self.messages = messages
        self.deleted: list[int] = []

    async def history(self, *, limit: int, before: Any) -> Any:
        for message in self.messages:
            yield message

    async def delete_messages(self, chosen: list[Any], *, reason: str) -> None:
        self.deleted = [message.id for message in chosen]


def message(id_: int, author: int = 1, *, days: int = 0, pinned: bool = False) -> Any:
    at = discord.utils.utcnow() - dt.timedelta(days=days)
    return SimpleNamespace(id=id_, author=SimpleNamespace(id=author), created_at=at, pinned=pinned)


async def test_clear() -> None:
    world = World()
    world.channel = History(
        message(1), message(2, pinned=True), message(3, author=2), message(4), message(5, days=20)
    )
    assert await world.run("clear", 2) == "Deleted messages: **2**."
    assert world.channel.deleted == [1, 3]
    await world.run("clear", 100)
    assert world.channel.deleted == [1, 3, 4]  # nothing pinned or older than two weeks
    await world.run("clear", 100, SimpleNamespace(id=2))
    assert world.channel.deleted == [3]
    assert await world.refused("clear", 5, SimpleNamespace(id=9)) == "no_messages"


def test_signatures() -> None:
    moderator: Any = SimpleNamespace(id=MOD, name="marie.x")
    bot = SimpleNamespace(id=BOT)
    for reason in ("spam (again): yes", None):
        who, why = read_reason(bot, signed_reason(moderator, reason), BOT)
        assert (who.id, who.name, why) == (MOD, "marie.x", reason)
    # Someone else writing a signature by hand does not pass for another moderator.
    impostor = SimpleNamespace(id=MEMBER)
    forged = signed_reason(moderator, "x")
    assert read_reason(impostor, forged, BOT) == (impostor, forged)
    assert read_reason(bot, "Automatic roles", BOT) == (bot, "Automatic roles")
    assert len(signed_reason(moderator, "x" * 600)) == 512
