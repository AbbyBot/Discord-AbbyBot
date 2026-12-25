import pytest
from pydantic import ValidationError

from abbybot_core.guild_config import (
    AutoroleConfig,
    GuildConfig,
    LogCategory,
    LogConfig,
    LogEvent,
    WelcomeConfig,
    events_of,
    render_message,
)
from abbybot_core.i18n import Locale, messages


def test_everything_is_off_by_default() -> None:
    config = GuildConfig.parse({})
    assert not config.welcome.enabled and not config.autorole.enabled
    assert not any(config.log(category).enabled for category in LogCategory)


def test_ids_survive_json_as_strings() -> None:
    big = 2**62 + 1  # not representable as a JavaScript number
    dumped = GuildConfig(welcome=WelcomeConfig(enabled=True, channel_id=big)).model_dump(
        mode="json"
    )
    assert dumped["welcome"]["channel_id"] == str(big)
    assert GuildConfig.parse(dumped).welcome.channel_id == big


def test_an_invalid_module_does_not_affect_the_others() -> None:
    config = GuildConfig.parse(
        {"welcome": {"enabled": "what"}, "goodbye": {"enabled": True, "channel_id": "7"}}
    )
    assert config.welcome == WelcomeConfig()
    assert config.goodbye.channel_id == 7


def test_enabled_modules_need_a_target() -> None:
    with pytest.raises(ValidationError, match="channel_required"):
        LogConfig(enabled=True)
    with pytest.raises(ValidationError, match="roles_required"):
        AutoroleConfig(enabled=True)


def test_log_selection() -> None:
    everything = LogConfig(enabled=True, channel_id=1)
    assert everything.wants(LogEvent.BAN)
    only_bans = LogConfig(enabled=True, channel_id=1, events=[LogEvent.BAN])
    assert only_bans.wants(LogEvent.BAN) and not only_bans.wants(LogEvent.KICK)
    assert not LogConfig(channel_id=1).wants(LogEvent.BAN)
    assert all(events_of(category) for category in LogCategory)


def test_render_message_only_replaces_known_placeholders() -> None:
    text = render_message(
        "Hi {user_mention} {user_name}, {server} has {member_count}. {other} {server.__class__}",
        user_mention="<@1>",
        user_name="{server}",  # a name that looks like a placeholder stays literal
        server="Home",
        member_count=3,
    )
    assert text == "Hi <@1> {server}, Home has 3. {other} {server.__class__}"


@pytest.mark.parametrize("locale", list(Locale))
def test_default_messages_exist(locale: Locale) -> None:
    for key in ("greetings.welcome", "greetings.goodbye", "greetings.dm"):
        assert key in messages(locale)
