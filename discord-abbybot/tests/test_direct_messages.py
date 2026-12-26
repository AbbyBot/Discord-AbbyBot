"""Private messages, with stand-ins for the Discord objects."""

from types import SimpleNamespace
from typing import Any

import pytest
from discord import app_commands

from abbybot_bot.bot import EXTENSIONS, IMAGE_EXTENSION, AbbyBot
from abbybot_bot.cogs.direct_messages import DirectMessages, links_view
from abbybot_bot.config import BotSettings
from abbybot_core.permissions import invite_url

FAN, OPTED_OUT = 1, 2
WEB = "https://abby.example"


class World:
    def __init__(self) -> None:
        self.sent: list[Any] = []

        async def participates(id_: int) -> bool:
            return id_ != OPTED_OUT

        async def get_context(message: Any) -> Any:
            return SimpleNamespace(valid=message.command)

        bot: Any = SimpleNamespace(
            application_id=99,
            settings=SimpleNamespace(web_url=WEB),
            get_context=get_context,
            services=SimpleNamespace(users=SimpleNamespace(participates=participates)),
        )
        self.cog = DirectMessages(bot)

    async def write(self, author: int = FAN, **options: Any) -> None:
        async def send(**answer: Any) -> None:
            self.sent.append(answer)

        values = {"guild": None, "bot": False, "system": False, "command": False} | options
        message: Any = SimpleNamespace(
            guild=values["guild"],
            author=SimpleNamespace(id=author, bot=values["bot"]),
            is_system=lambda: values["system"],
            command=values["command"],
            channel=SimpleNamespace(send=send),
        )
        await self.cog.on_message(message)


async def test_explains_it_in_both_languages_with_the_links() -> None:
    world = World()
    await world.write()
    text = world.sent[0]["embed"].description
    assert "only work in servers" in text and "Solo funciono en servidores" in text
    assert [button.url for button in world.sent[0]["view"].children] == [invite_url(99), WEB]


async def test_answers_once_to_each_person() -> None:
    world = World()
    for author in (FAN, FAN, 3):
        await world.write(author)
    assert len(world.sent) == 2


@pytest.mark.parametrize(
    "options",
    [
        {"guild": SimpleNamespace(id=5)},
        {"bot": True},  # herself included
        {"system": True},
        {"command": True},  # the owner's
        {"author": OPTED_OUT},
    ],
)
async def test_says_nothing(options: dict[str, Any]) -> None:
    world = World()
    await world.write(**options)
    assert world.sent == []


@pytest.mark.parametrize("web_url", [None, "http://localhost:5173"])
async def test_the_website_is_only_linked_when_it_is_public(web_url: str | None) -> None:
    assert len(links_view(99, web_url).children) == 1


async def test_only_privacy_is_offered_in_private_messages() -> None:
    settings = BotSettings(
        _env_file=None,  # type: ignore[call-arg]
        database_url="postgresql+asyncpg://user:pass@localhost/db",
        discord_token="token",
    )
    bot = AbbyBot(settings)
    for extension in (*EXTENSIONS, IMAGE_EXTENSION):
        await bot.load_extension(extension)
    contexts = {c.name: c.to_dict(bot.tree)["contexts"] for c in bot.tree.get_commands()}
    guild, bot_dm = 0, 1  # Discord's numbers
    assert contexts.pop("privacy") == [guild, bot_dm]
    assert contexts and all(value == [guild] for value in contexts.values()), contexts
    assert isinstance(bot.tree.get_command("privacy"), app_commands.Group)
