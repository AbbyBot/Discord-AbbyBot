import pytest
from pydantic import ValidationError

from abbybot_bot.config import BotSettings

BASE_ENV = {
    "DATABASE_URL": "postgresql+asyncpg://user:pass@localhost/db",
    "DISCORD_TOKEN": "token",
}


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    for name in ("DEV_GUILD_ID", "EMOJIS", "SYNC_COMMANDS"):
        monkeypatch.delenv(name, raising=False)
    for name, value in BASE_ENV.items():
        monkeypatch.setenv(name, value)
    return monkeypatch


def load() -> BotSettings:
    return BotSettings(_env_file=None)  # type: ignore[call-arg]


def test_defaults(env: pytest.MonkeyPatch) -> None:
    settings = load()
    assert settings.discord_token.get_secret_value() == "token"
    assert settings.dev_guild_id is None
    assert settings.sync_commands is False
    assert settings.emojis == []


def test_parses_emojis_and_dev_guild(env: pytest.MonkeyPatch) -> None:
    env.setenv("EMOJIS", " <:a:1>, <:b:2> ,, ")
    env.setenv("DEV_GUILD_ID", "1234")
    settings = load()
    assert settings.emojis == ["<:a:1>", "<:b:2>"]
    assert settings.dev_guild_id == 1234


def test_blank_dev_guild_is_none(env: pytest.MonkeyPatch) -> None:
    env.setenv("DEV_GUILD_ID", "")
    assert load().dev_guild_id is None


@pytest.mark.parametrize("token", ["", "   "])
def test_token_is_required(env: pytest.MonkeyPatch, token: str) -> None:
    env.setenv("DISCORD_TOKEN", token)
    with pytest.raises(ValidationError, match="DISCORD_TOKEN"):
        load()


def test_token_is_not_leaked_in_repr(env: pytest.MonkeyPatch) -> None:
    assert "token'" not in repr(load())
