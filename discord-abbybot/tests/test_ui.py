import importlib
from types import SimpleNamespace
from typing import Any

import discord
import pytest
from discord import app_commands

from abbybot_bot.bot import EXTENSIONS, build_intents
from abbybot_bot.ui.convert import locale_from_discord
from abbybot_bot.ui.errors import classify
from abbybot_bot.ui.translator import AbbyTranslator, command_description
from abbybot_core.i18n import Locale, messages


@pytest.mark.parametrize(
    ("discord_locale", "expected"),
    [
        (discord.Locale.spain_spanish, Locale.ES),
        (discord.Locale.latin_american_spanish, Locale.ES),
        (discord.Locale.american_english, Locale.EN),
        (discord.Locale.japanese, Locale.EN),
        (None, Locale.EN),
    ],
)
def test_locale_from_discord(discord_locale: discord.Locale | None, expected: Locale) -> None:
    assert locale_from_discord(discord_locale) is expected


def test_classify_known_errors() -> None:
    assert classify(app_commands.NoPrivateMessage()).key == "errors.guild_only"
    assert classify(app_commands.MissingPermissions(["administrator"])).key == "errors.admin_only"

    cooldown = app_commands.CommandOnCooldown(app_commands.Cooldown(1, 10), retry_after=2.1)
    reply = classify(cooldown)
    assert (reply.key, reply.params, reply.expected) == ("errors.cooldown", {"seconds": 3}, True)


def test_classify_command_not_found_as_expected() -> None:
    reply = classify(app_commands.CommandNotFound("userinfo", []))
    assert (reply.key, reply.expected) == ("errors.command_not_found", True)


def test_classify_unknown_errors_as_unexpected() -> None:
    reply = classify(app_commands.AppCommandError("boom"))
    assert reply.key == "errors.unexpected"
    assert reply.expected is False


async def test_translator() -> None:
    translator = AbbyTranslator()
    description = command_description("Check AbbyBot's latency.", "ping")
    context: Any = SimpleNamespace()
    spanish = await translator.translate(description, discord.Locale.spain_spanish, context)
    assert spanish == messages(Locale.ES)["commands.ping"]
    assert await translator.translate(description, discord.Locale.british_english, context) is None
    plain = app_commands.locale_str("No key")
    assert await translator.translate(plain, discord.Locale.spain_spanish, context) is None


def test_every_command_description_has_a_translation_key() -> None:
    for locale in Locale:
        for name in ("ping",):
            assert f"commands.{name}" in messages(locale)


@pytest.mark.parametrize("extension", EXTENSIONS)
def test_extensions_expose_setup(extension: str) -> None:
    module = importlib.import_module(extension)
    assert callable(module.setup)


def test_intents_are_minimal() -> None:
    intents = build_intents()
    assert intents.members and intents.guilds and intents.guild_messages
    assert not intents.message_content
    assert not intents.presences
