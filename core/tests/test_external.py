import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from typing import Any

import httpx
import pytest

from abbybot_core import external
from abbybot_core.cache import MemoryCache
from abbybot_core.error_reports import describe_error
from abbybot_core.errors import (
    ExternalNotFoundError,
    ExternalRejectedError,
    ExternalUnavailableError,
)
from abbybot_core.external import ExternalApi


class Service:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.reply: Callable[[], httpx.Response] = lambda: httpx.Response(200, json={"ok": True})

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(str(request.url))
        await asyncio.sleep(0)
        return self.reply()


@pytest.fixture
def service() -> Service:
    return Service()


@pytest.fixture
async def api(service: Service) -> AsyncIterator[ExternalApi]:
    async with httpx.AsyncClient(transport=httpx.MockTransport(service)) as http:
        yield ExternalApi(http, MemoryCache(), name="Cats", base_url="https://cats.example/v1/")


async def test_same_question_is_asked_once(api: ExternalApi, service: Service) -> None:
    ask: Any = [api.get_json("/cat", {"b": 1, "a": 2}, ttl=60) for _ in range(5)]
    assert await asyncio.gather(*ask) == [{"ok": True}] * 5
    await api.get_json("/cat", {"a": 2, "b": 1}, ttl=60)
    assert len(service.calls) == 1
    await api.get_json("/cat", {"a": 3}, ttl=60)
    assert len(service.calls) == 2


async def test_random_content_is_not_cached(api: ExternalApi, service: Service) -> None:
    await api.get_json("/random")
    await api.get_json("/random")
    assert len(service.calls) == 2


async def test_old_answer_stands_in_for_a_failure(
    api: ExternalApi, service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    await api.get_json("/cat", ttl=0.001)
    await asyncio.sleep(0.01)
    service.reply = lambda: httpx.Response(500)
    assert await api.get_json("/cat", ttl=0.001) == {"ok": True}
    assert len(service.calls) == 2


async def test_rate_limits_are_obeyed(api: ExternalApi, service: Service) -> None:
    service.reply = lambda: httpx.Response(429, headers={"Retry-After": "60"})
    for _ in range(3):
        with pytest.raises(ExternalUnavailableError):
            await api.get_json("/cat")
    assert len(service.calls) == 1


async def test_a_service_that_is_down_is_left_alone_for_a_while(
    api: ExternalApi, service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(external, "PAUSE", 0.05)
    service.reply = lambda: httpx.Response(503)
    for _ in range(10):
        with pytest.raises(ExternalUnavailableError):
            await api.get_json("/cat")
    assert len(service.calls) == external.FAILURES_TO_PAUSE
    await asyncio.sleep(0.06)
    service.reply = lambda: httpx.Response(200, json=1)
    assert await api.get_json("/cat") == 1


async def test_slow_large_and_broken_answers(
    api: ExternalApi, service: Service, monkeypatch: pytest.MonkeyPatch
) -> None:
    service.reply = lambda: httpx.Response(200, text="<html>")
    with pytest.raises(ExternalUnavailableError):
        await api.get_json("/cat")
    monkeypatch.setattr(external, "MAX_BYTES", 3)
    service.reply = lambda: httpx.Response(200, json="long")
    with pytest.raises(ExternalUnavailableError):
        await api.get_json("/cat")

    async def slow(_: httpx.Request) -> httpx.Response:
        await asyncio.sleep(1)
        return httpx.Response(200, json=1)

    monkeypatch.setattr(external, "TIMEOUT", 0.01)
    async with httpx.AsyncClient(transport=httpx.MockTransport(slow)) as http:
        slow_api = ExternalApi(http, MemoryCache(), name="Slow", base_url="https://s.example")
        with pytest.raises(ExternalUnavailableError):
            await slow_api.get_json("/cat")


async def test_not_found_is_not_a_failure(api: ExternalApi, service: Service) -> None:
    service.reply = lambda: httpx.Response(404)
    for _ in range(external.FAILURES_TO_PAUSE + 1):
        with pytest.raises(ExternalNotFoundError):
            await api.get_json("/cat")
    assert len(service.calls) == external.FAILURES_TO_PAUSE + 1


async def test_keys_do_not_reach_the_log(
    api: ExternalApi, service: Service, caplog: pytest.LogCaptureFixture
) -> None:
    service.reply = lambda: httpx.Response(500)
    with caplog.at_level(logging.WARNING), pytest.raises(ExternalUnavailableError):
        await api.get_json("/cat", {"api_key": "hunter2"})
    assert "Cats failed" in caplog.text and "hunter2" not in caplog.text


async def test_a_rejection_is_reported_without_the_question(
    api: ExternalApi, service: Service, caplog: pytest.LogCaptureFixture
) -> None:
    service.reply = lambda: httpx.Response(403)
    with pytest.raises(ExternalUnavailableError):
        await api.get_json("/cat", {"q": "marie"})
    (record,) = caplog.records
    assert record.exc_info and isinstance(record.exc_info[1], ExternalRejectedError)
    report = describe_error(record.exc_info[1], source="bot", place=record.__dict__["place"])
    assert (report.place, report.detail) == ("Cats", "HTTP 403")
    assert "marie" not in caplog.text + repr(report)
