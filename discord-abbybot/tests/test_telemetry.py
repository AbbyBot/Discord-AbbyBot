"""What the bot reports about failed and finished commands."""

import logging
from types import SimpleNamespace
from typing import Any

import discord
import pytest
from discord import app_commands

from abbybot_bot.bot import AbbyBot, AbbyCommandTree
from abbybot_bot.config import BotSettings
from abbybot_bot.ui.errors import NotParticipatingError, RefusedError
from abbybot_core.error_reports import ErrorReport
from abbybot_core.services import Outcome


class Interaction(SimpleNamespace):
    def __init__(self) -> None:
        self.answers: list[str] = []
        self.counted: list[tuple[str, Outcome]] = []
        super().__init__(
            type=discord.InteractionType.application_command,
            command=SimpleNamespace(qualified_name="weather", name="weather", root_parent=None),
            guild_id=1,
            guild=None,
            locale=discord.Locale.american_english,
            user=SimpleNamespace(id=77, name="marie"),
            client=SimpleNamespace(count_use=lambda *use: self.counted.append(use)),
            response=SimpleNamespace(is_done=lambda: False, send_message=self._answer),
        )

    async def _answer(self, text: str, **_: Any) -> None:
        self.answers.append(text)


async def _fail_with(error: Exception) -> Interaction:
    interaction: Any = Interaction()
    client: Any = discord.Client(intents=discord.Intents.none())
    failure: Any = error
    await AbbyCommandTree(client).on_error(interaction, failure)
    done: Interaction = interaction
    return done


async def test_users_get_the_code_of_the_error(caplog: pytest.LogCaptureFixture) -> None:
    command: Any = SimpleNamespace(name="weather")
    with caplog.at_level(logging.ERROR):
        error = app_commands.CommandInvokeError(command, KeyError("marie"))
        interaction = await _fail_with(error)
    (record,) = caplog.records
    report = record.__dict__["report"]
    assert isinstance(report, ErrorReport)
    assert (report.place, report.type, report.guild_id) == ("/weather", "KeyError", 1)
    assert f"`{report.code}`" in interaction.answers[0]
    assert interaction.counted == [("weather", Outcome.FAILED)]


async def test_refused_commands_are_not_errors() -> None:
    interaction = await _fail_with(RefusedError("errors.administrators_only"))
    assert interaction.counted == [("weather", Outcome.REFUSED)]


async def test_people_who_opted_out_are_not_counted() -> None:
    assert (await _fail_with(NotParticipatingError())).counted == []


@pytest.mark.parametrize(
    ("subject", "guild_id"),
    [
        (SimpleNamespace(guild=SimpleNamespace(id=5)), 5),  # a message, a member...
        (SimpleNamespace(guild_id=6), 6),  # a raw event
        (SimpleNamespace(guild=None), None),  # a direct message
    ],
)
async def test_failed_events_say_where(
    subject: Any, guild_id: int | None, caplog: pytest.LogCaptureFixture
) -> None:
    settings = BotSettings(
        _env_file=None,  # type: ignore[call-arg]
        database_url="postgresql+asyncpg://user:pass@localhost/db",
        discord_token="token",
    )
    bot = AbbyBot(settings)
    try:
        raise KeyError("x")
    except KeyError:
        await bot.on_error("on_message", subject)
    (record,) = caplog.records
    assert (record.__dict__["place"], record.__dict__["guild_id"]) == ("on_message", guild_id)
