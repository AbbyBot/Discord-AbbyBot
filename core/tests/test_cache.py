import pytest

from abbybot_core import cache as cache_module
from abbybot_core.cache import MemoryCache


async def test_set_get_delete() -> None:
    cache = MemoryCache()
    assert await cache.get("missing") is None
    await cache.set("key", {"locale": "es"})
    assert await cache.get("key") == {"locale": "es"}
    await cache.delete("key")
    assert await cache.get("key") is None


async def test_entries_expire(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 1000.0
    monkeypatch.setattr(cache_module.time, "monotonic", lambda: now)
    cache = MemoryCache(default_ttl=10)
    await cache.set("key", 1)
    await cache.set("forever", 2, ttl=None)
    await cache.set("short", 3, ttl=1)

    now += 5
    assert await cache.get("key") == 1
    assert await cache.get("short") is None

    now += 10
    assert await cache.get("key") is None


async def test_no_default_ttl_keeps_entries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cache_module.time, "monotonic", lambda: 0.0)
    cache = MemoryCache(default_ttl=None)
    await cache.set("key", 1)
    monkeypatch.setattr(cache_module.time, "monotonic", lambda: 1e9)
    assert await cache.get("key") == 1


async def test_evicts_oldest_entry_when_full() -> None:
    cache = MemoryCache(max_entries=2)
    await cache.set("a", 1)
    await cache.set("b", 2)
    await cache.set("c", 3)
    assert await cache.get("a") is None
    assert await cache.get("b") == 2
    assert await cache.get("c") == 3
