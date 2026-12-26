"""Delivery problems and test messages, over a small stand-in for Redis."""

import asyncio
from typing import Any

import pytest

from abbybot_core import requests as requests_module
from abbybot_core.deliveries import Delivery, RedisDeliveries
from abbybot_core.guild_config import GoodbyeConfig
from abbybot_core.i18n import Locale
from abbybot_core.requests import BotOfflineError
from abbybot_core.samples import RedisSamples, SampleKind, SampleRequest


class FakeRedis:
    def __init__(self) -> None:
        self.hashes: dict[str, dict[bytes, bytes]] = {}
        self.values: dict[str, bytes] = {}
        self.published: list[str] = []
        self.listeners = 1
        self.writes = 0

    async def hset(self, key: str, field: str, value: str) -> None:
        self.writes += 1
        self.hashes.setdefault(key, {})[field.encode()] = value.encode()

    async def hdel(self, key: str, *fields: str) -> None:
        self.writes += 1
        for field in fields:
            self.hashes.get(key, {}).pop(field.encode(), None)

    async def hgetall(self, key: str) -> dict[bytes, bytes]:
        return self.hashes.get(key, {})

    async def expire(self, key: str, seconds: int) -> None: ...

    async def publish(self, channel: str, message: str) -> int:
        self.published.append(message)
        return self.listeners

    async def set(self, key: str, value: str, ex: int) -> None:
        self.values[key] = value.encode()

    async def getdel(self, key: str) -> bytes | None:
        return self.values.pop(key, None)


async def test_problems_disappear_when_things_work_again() -> None:
    redis: Any = FakeRedis()
    deliveries = RedisDeliveries(redis)
    await deliveries.record(1, "welcome", Delivery.FORBIDDEN)
    await deliveries.record(1, "autorole", Delivery.ROLES_FORBIDDEN)
    assert {p.module: p.reason for p in await deliveries.problems(1)} == {
        "welcome": Delivery.FORBIDDEN,
        "autorole": Delivery.ROLES_FORBIDDEN,
    }
    await deliveries.record(1, "welcome", Delivery.SENT)
    await deliveries.clear(1, ["autorole"])
    assert await deliveries.problems(1) == []


async def test_normal_traffic_does_not_write() -> None:
    redis: Any = FakeRedis()
    deliveries = RedisDeliveries(redis)
    for _ in range(10):
        await deliveries.record(1, "welcome", Delivery.SENT)
    assert redis.writes == 1


async def test_deliveries_never_fail() -> None:
    broken: Any = None  # any use raises
    deliveries = RedisDeliveries(broken)
    await deliveries.record(1, "welcome", Delivery.FAILED)
    await deliveries.clear(1, ["welcome"])
    assert await deliveries.problems(1) == []


async def test_sample_round_trip() -> None:
    redis: Any = FakeRedis()
    samples = RedisSamples(redis)
    config = GoodbyeConfig(enabled=True, channel_id=2**60)
    sending = asyncio.create_task(samples.send(1, 7, SampleKind.GOODBYE, Locale.ES, config))
    await asyncio.sleep(0)
    request = SampleRequest.model_validate_json(redis.published[0])
    assert GoodbyeConfig.model_validate(request.config) == config
    await samples.answer(request, Delivery.FORBIDDEN)
    assert await sending is Delivery.FORBIDDEN


@pytest.mark.parametrize("listeners", [0, 1])  # not connected, or connected but silent
async def test_offline_bot(listeners: int, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(requests_module, "ANSWER_TIMEOUT", 0)
    redis: Any = FakeRedis()
    redis.listeners = listeners
    with pytest.raises(BotOfflineError):
        await RedisSamples(redis).send(1, 7, SampleKind.GOODBYE, Locale.ES, GoodbyeConfig())
