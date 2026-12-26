"""Tells the team, in a private Discord channel, that a service is down or an error is new.

It uses a webhook, which does not need the bot to be running, and lives in the API, which is not
one of the services it watches. If the API or the whole machine is down, nobody is told: that takes
a monitor somewhere else.
"""

import asyncio
import logging
from collections import Counter
from collections.abc import Sequence
from typing import Protocol

import httpx

from abbybot_api.config import ApiSettings
from abbybot_api.health import Health
from abbybot_core.i18n import t
from abbybot_core.services import ErrorNews, TelemetryService
from abbybot_core.status import StatusBoard

log = logging.getLogger(__name__)

CHECK_EVERY = 60.0  # seconds
MISSES = 3  # checks in a row before telling, so that updates and restarts go unnoticed
ERRORS_SHOWN = 5
# Without Redis there is no way to know about these.
_THROUGH_REDIS = {"bot", "worker"}


class AlertError(Exception):
    """Discord did not take the message."""


class Alerts(Protocol):
    @property
    def enabled(self) -> bool: ...

    async def test(self) -> None:
        """Send a message to see that they arrive. Raises ``AlertError``."""
        ...


class WebhookAlerts:
    def __init__(
        self,
        settings: ApiSettings,
        http: httpx.AsyncClient,
        *,
        health: Health,
        status: StatusBoard,
        telemetry: TelemetryService,
    ) -> None:
        self._url = settings.alerts_webhook_url
        self._locale = settings.alerts_language
        self._panel = f"{settings.web_url}/admin"
        self._http = http
        self._health = health
        self._status = status
        self._telemetry = telemetry
        self._misses: Counter[str] = Counter()
        self._down: set[str] = set()  # those the team was told about
        self._task: asyncio.Task[None] | None = None

    @property
    def enabled(self) -> bool:
        return self._url is not None

    def start(self) -> None:
        if self.enabled:
            self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None

    async def test(self) -> None:
        await self._send(t("alerts.test", self._locale))

    async def _run(self) -> None:
        while True:
            await asyncio.sleep(CHECK_EVERY)
            # Apart: a database that is down must not prevent telling precisely that.
            for check in (self.check_services, self.check_errors):
                try:
                    await check()
                except Exception as error:
                    # Only the type: the text may have the address of the webhook. It is a
                    # warning because an error would become another alert.
                    log.warning("Alerts: %s failed (%s)", check.__name__, type(error).__name__)

    # --- services ---------------------------------------------------------------------------------

    async def check_services(self) -> None:
        works = await self._health.check()
        if works["redis"]:
            works["bot"] = await self._status.read() is not None
        else:
            works = {name: ok for name, ok in works.items() if name not in _THROUGH_REDIS}
        for name, ok in works.items():
            self._misses[name] = 0 if ok else self._misses[name] + 1

        fell = {name for name in works if self._misses[name] >= MISSES} - self._down
        back = {name for name, ok in works.items() if ok} & self._down
        lines = [
            t(f"alerts.{key}", self._locale, services=self._names(names))
            for key, names in (("down", fell), ("back", back))
            if names
        ]
        if lines:
            await self._send("\n".join(lines))
            self._down = (self._down | fell) - back  # once told: otherwise, again next time

    def _names(self, services: set[str]) -> str:
        return ", ".join(t(f"alerts.service.{name}", self._locale) for name in sorted(services))

    # --- errors -----------------------------------------------------------------------------------

    async def check_errors(self) -> None:
        news = await self._telemetry.news()
        if news:
            await self._send(self._describe(news))
            await self._telemetry.told([error.code for error in news])

    def _describe(self, news: Sequence[ErrorNews]) -> str:
        lines = [t("alerts.errors", self._locale)]
        for error in news[:ERRORS_SHOWN]:
            kind = error.type.rpartition(".")[2] + (f" ({error.detail})" if error.detail else "")
            link = f"[{error.code}](<{self._panel}/errors?search={error.code}>)"
            lines.append(f"- {link} `{error.place[:60]}` · {kind[:80]}")
        if len(news) > ERRORS_SHOWN:
            lines.append(t("alerts.more", self._locale, count=len(news) - ERRORS_SHOWN))
        return "\n".join(lines)

    # --- sending ----------------------------------------------------------------------------------

    async def _send(self, text: str) -> None:
        assert self._url is not None
        try:
            response = await self._http.post(
                self._url.get_secret_value(),
                json={"content": text, "username": "AbbyBot", "allowed_mentions": {"parse": []}},
            )
        except httpx.HTTPError as error:
            raise AlertError(type(error).__name__) from None
        if not response.is_success:
            log.warning("Discord rejected an alert: %d", response.status_code)
            raise AlertError(str(response.status_code))
