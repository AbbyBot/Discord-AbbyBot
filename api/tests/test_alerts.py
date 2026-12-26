"""Alerts to the private channel: when they are sent, and what they say."""

import json
from typing import Any

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from abbybot_api.alerts import ERRORS_SHOWN, MISSES, AlertError, WebhookAlerts
from abbybot_api.config import ApiSettings
from abbybot_core.i18n import Locale
from abbybot_core.services import ErrorNews
from abbybot_core.status import BotStatus

WEBHOOK = "https://discord.com/api/webhooks/123/very-secret_token"


def _settings(**overrides: Any) -> ApiSettings:
    return ApiSettings(
        _env_file=None,  # type: ignore[call-arg]
        database_url="postgresql+asyncpg://user:pass@localhost/db",
        discord_token="token",
        discord_client_id="1",
        discord_client_secret="secret",
        web_url="https://abby.test",
        **{"alerts_webhook_url": WEBHOOK, **overrides},
    )


class World:
    """Discord, the services and the errors."""

    def __init__(self, **settings: Any) -> None:
        self.messages: list[str] = []
        self.accepts = True
        self.works = dict.fromkeys(("worker", "database", "redis", "storage"), True)
        self.bot = True
        self.errors: list[ErrorNews] = []
        self.alerted: list[str] = []
        http = httpx.AsyncClient(transport=httpx.MockTransport(self._discord))
        me: Any = self
        self.alerts = WebhookAlerts(_settings(**settings), http, health=me, status=me, telemetry=me)

    def _discord(self, request: httpx.Request) -> httpx.Response:
        assert str(request.url) == WEBHOOK
        body = json.loads(request.content)
        assert body["allowed_mentions"] == {"parse": []}
        if not self.accepts:
            return httpx.Response(404)
        self.messages.append(body["content"])
        return httpx.Response(204)

    async def check(self) -> dict[str, bool]:
        return dict(self.works)

    async def read(self) -> BotStatus | None:
        assert self.works["redis"], "it would fail"
        return BotStatus(40) if self.bot else None

    async def news(self) -> list[ErrorNews]:
        return self.errors

    async def told(self, codes: list[str]) -> None:
        self.alerted += codes

    async def look(self, times: int = 1) -> list[str]:
        """Check the services that many times. Returns the messages this caused."""
        before = len(self.messages)
        for _ in range(times):
            await self.alerts.check_services()
        return self.messages[before:]


async def test_a_service_that_falls_is_told_once_and_when_it_is_back() -> None:
    world = World()
    world.works["worker"] = False
    assert await world.look(MISSES - 1) == []
    assert await world.look() == ["🔴 Not answering: Worker"]
    assert await world.look(10) == []
    world.works["worker"] = True
    assert await world.look(3) == ["🟢 Working again: Worker"]


async def test_restarts_go_unnoticed() -> None:
    world = World()
    for _ in range(5):
        world.bot = False
        assert await world.look(MISSES - 1) == []
        world.bot = True
        assert await world.look() == []


async def test_without_redis_only_redis_is_blamed() -> None:
    world = World(alerts_language="es")
    world.works |= {"redis": False, "worker": False}
    world.bot = False
    assert await world.look(MISSES + 3) == ["🔴 No responde: Redis"]
    world.works |= {"redis": True, "worker": True}
    world.bot = True
    assert await world.look() == ["🟢 Volvió a funcionar: Redis"]


async def test_what_discord_does_not_take_is_sent_later() -> None:
    world = World()
    world.bot = False
    world.accepts = False
    world.errors = [ErrorNews("Z6F3RW", "/weather", "KeyError", None)]
    await world.look(MISSES - 1)
    for check in (world.alerts.check_services, world.alerts.check_errors):
        with pytest.raises(AlertError) as caught:
            await check()
        assert "secret" not in str(caught.value)
    assert not world.alerted
    world.accepts = True
    assert await world.look() == ["🔴 Not answering: Discord bot"]
    await world.alerts.check_errors()
    assert world.alerted == ["Z6F3RW"]


async def test_new_errors_link_to_the_panel() -> None:
    world = World()
    await world.alerts.check_errors()
    assert world.messages == []
    world.errors = [ErrorNews("Z6F3RW", "/weather", "discord.errors.HTTPException", "HTTP 401")]
    await world.alerts.check_errors()
    link = "[Z6F3RW](<https://abby.test/admin/errors?search=Z6F3RW>)"
    assert world.messages == [f"⚠️ New errors:\n- {link} `/weather` · HTTPException (HTTP 401)"]


async def test_many_errors_fit_in_a_message() -> None:
    world = World()
    world.errors = [ErrorNews(f"{n:06}", "p" * 100, "t" * 150, "d" * 100) for n in range(40)]
    await world.alerts.check_errors()
    (message,) = world.messages
    assert len(message) < 2000 and message.count("search=") == ERRORS_SHOWN
    assert f"{40 - ERRORS_SHOWN} more" in message
    assert len(world.alerted) == 40


async def test_no_answer_from_discord_is_an_alert_error() -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"no route to {request.url}")

    world = World()
    world.alerts._http = httpx.AsyncClient(transport=httpx.MockTransport(fail))
    with pytest.raises(AlertError, match=r"^ConnectError$"):
        await world.alerts.test()


async def test_without_a_webhook_nothing_runs() -> None:
    alerts = World(alerts_webhook_url="").alerts
    alerts.start()
    assert not alerts.enabled and alerts._task is None
    await alerts.stop()


def test_settings() -> None:
    settings = _settings(alerts_webhook_url=f" {WEBHOOK} ", alerts_language="")
    assert settings.alerts_webhook_url == SecretStr(WEBHOOK)
    assert settings.alerts_language is Locale.EN
    assert "very-secret" not in repr(settings)
    for wrong in ("https://evil.example/api/webhooks/1/x", "http://discord.com/api/webhooks/1/x"):
        with pytest.raises(ValidationError):
            _settings(alerts_webhook_url=wrong)
