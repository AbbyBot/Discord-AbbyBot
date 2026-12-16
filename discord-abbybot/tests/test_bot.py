import logging
from types import SimpleNamespace
from typing import Any

import discord
import pytest

from abbybot_bot.bot import AbbyBot
from abbybot_bot.config import BotSettings


def make_bot(**overrides: Any) -> AbbyBot:
    settings = BotSettings(
        _env_file=None,  # type: ignore[call-arg]
        database_url="postgresql+asyncpg://user:pass@localhost/db",
        discord_token="token",
        **overrides,
    )
    return AbbyBot(settings)


async def test_failed_dev_guild_sync_is_logged_not_raised(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    bot = make_bot(dev_guild_id=123)

    async def forbidden(**_: Any) -> list[Any]:
        response: Any = SimpleNamespace(status=403, reason="Forbidden")
        raise discord.Forbidden(response, {"code": 50001, "message": "Missing Access"})

    monkeypatch.setattr(bot.tree, "sync", forbidden)
    with caplog.at_level(logging.ERROR):
        await bot.sync_commands_on_startup()
    assert "DEV_GUILD_ID=123" in caplog.text


async def test_no_sync_without_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    bot = make_bot()
    calls: list[Any] = []

    async def record(**kwargs: Any) -> list[Any]:
        calls.append(kwargs)
        return []

    monkeypatch.setattr(bot.tree, "sync", record)
    await bot.sync_commands_on_startup()
    assert calls == []
