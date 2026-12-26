import logging
from types import SimpleNamespace
from typing import Any

import discord
import pytest
from discord import app_commands

from abbybot_bot.bot import EXTENSIONS, IMAGE_EXTENSION, OPT_OUT_ALLOWED_COMMANDS, AbbyBot
from abbybot_bot.catalogue import WEBSITE_COPY, build
from abbybot_bot.commands_sync import publish_if_changed
from abbybot_bot.config import BotSettings
from abbybot_bot.ui.errors import NotParticipatingError
from abbybot_core.i18n import Locale, messages


def make_bot(**overrides: Any) -> AbbyBot:
    settings = BotSettings(
        _env_file=None,  # type: ignore[call-arg]
        database_url="postgresql+asyncpg://user:pass@localhost/db",
        discord_token="token",
        **overrides,
    )
    return AbbyBot(settings)


class FakeRedis:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    async def get(self, key: str) -> bytes | None:
        return self.values[key].encode() if key in self.values else None

    async def set(self, key: str, value: str, ex: int) -> None:
        self.values[key] = value


async def test_commands_are_published_only_when_they_change(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bot, redis, published = await _loaded_bot(), FakeRedis(), []

    async def sync(*, guild: Any = None) -> list[Any]:
        published.append(guild)
        return []

    monkeypatch.setattr(bot.tree, "sync", sync)
    for _ in range(2):
        await publish_if_changed(bot.tree, redis)  # type: ignore[arg-type]
    assert published == [None]  # once, and for every server
    bot.tree.remove_command("ping")
    await publish_if_changed(bot.tree, redis)  # type: ignore[arg-type]
    assert published == [None, None]


async def test_a_failed_publication_is_logged_and_tried_again(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    bot, redis = make_bot(), FakeRedis()

    async def fail() -> list[Any]:
        response: Any = SimpleNamespace(status=500, reason="Down")
        raise discord.HTTPException(response, "down")

    monkeypatch.setattr(bot.tree, "sync", fail)
    with caplog.at_level(logging.ERROR):
        await publish_if_changed(bot.tree, redis)  # type: ignore[arg-type]
    assert "Could not publish" in caplog.text and not redis.values


async def _loaded_bot() -> AbbyBot:
    bot = make_bot()
    for extension in (*EXTENSIONS, IMAGE_EXTENSION):
        await bot.load_extension(extension)
    return bot


async def test_the_website_lists_the_real_commands() -> None:
    assert WEBSITE_COPY.read_text() == await build(make_bot().settings), (
        "run: uv run python -m abbybot_bot.catalogue"
    )


async def test_every_command_text_has_translations() -> None:
    bot = await _loaded_bot()
    keys: set[str] = set()
    for command in bot.tree.walk_commands():
        keys.add("commands." + command.qualified_name.replace(" ", "_"))
        if isinstance(command, app_commands.Command):
            for parameter in command.parameters:
                hint = parameter.locale_description
                if hint is not None and "key" in hint.extras:
                    keys.add(hint.extras["key"])
                for choice in parameter.choices:
                    key = choice._locale_name.extras.get("key") if choice._locale_name else None
                    if key:
                        keys.add(key)
    assert {"params.city", "react.name.hug"} <= keys
    assert {"commands.privacy_leave", "rps.choice.rock", "image.effect.sepia"} <= keys
    for locale in Locale:
        missing = keys - set(messages(locale))
        assert not missing, (locale, missing)


def _interaction(command_name: str | None, participates: bool) -> Any:
    async def fake_participates(_: int) -> bool:
        return participates

    command = None
    if command_name is not None:
        command = SimpleNamespace(name=command_name, root_parent=None)
    services = SimpleNamespace(users=SimpleNamespace(participates=fake_participates))
    return SimpleNamespace(
        type=discord.InteractionType.application_command,
        command=command,
        user=SimpleNamespace(id=1),
        client=SimpleNamespace(services=services),
    )


async def test_opted_out_users_cannot_use_commands() -> None:
    tree = make_bot().tree
    assert await tree.interaction_check(_interaction("ping", participates=True))
    with pytest.raises(NotParticipatingError):
        await tree.interaction_check(_interaction("ping", participates=False))


async def test_privacy_and_help_stay_available_after_opting_out() -> None:
    tree = make_bot().tree
    for name in OPT_OUT_ALLOWED_COMMANDS:
        assert await tree.interaction_check(_interaction(name, participates=False))


async def test_commands_are_limited_per_user() -> None:
    tree = make_bot().tree
    interaction = _interaction("ping", participates=True)
    for _ in range(5):
        assert await tree.interaction_check(interaction)
    with pytest.raises(app_commands.CommandOnCooldown):
        await tree.interaction_check(interaction)
    interaction.type = discord.InteractionType.autocomplete
    assert await tree.interaction_check(interaction)
    other = _interaction("ping", participates=True)
    other.user.id = 2
    assert await tree.interaction_check(other)


async def test_no_command_needs_an_underscore() -> None:
    bot = await _loaded_bot()
    for command in bot.tree.walk_commands():
        names = [command.name]
        if isinstance(command, app_commands.Command):
            names += [parameter.display_name for parameter in command.parameters]
        assert not any("_" in name for name in names), (command.qualified_name, names)


def test_command_descriptions_fit_discord_limits() -> None:
    # Discord rejects the whole sync if any (localized) description exceeds 100 characters.
    for locale in Locale:
        for key, text in messages(locale).items():
            if key.startswith("commands."):
                assert len(text) <= 100, (locale, key, len(text))
