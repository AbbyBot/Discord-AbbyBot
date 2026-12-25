"""Key-value cache used for hot, re-derivable data (e.g. guild settings).

Services depend on the :class:`Cache` protocol only. :class:`MemoryCache` is enough while a single
bot process runs; a Redis implementation replaces it once AbbyBot runs on several nodes.
"""

import time
from typing import Any, Protocol


class Cache(Protocol):
    async def get(self, key: str) -> Any | None: ...

    async def set(self, key: str, value: Any, *, ttl: float | None = None) -> None: ...

    async def delete(self, key: str) -> None: ...


class MemoryCache:
    """In-process cache with optional per-key expiry. Not shared between processes."""

    def __init__(self, *, default_ttl: float | None = 300.0, max_entries: int = 10_000) -> None:
        self._default_ttl = default_ttl
        self._max_entries = max_entries
        self._entries: dict[str, tuple[Any, float | None]] = {}

    async def get(self, key: str) -> Any | None:
        entry = self._entries.get(key)
        if entry is None:
            return None
        value, expires_at = entry
        if expires_at is not None and expires_at <= time.monotonic():
            del self._entries[key]
            return None
        return value

    async def set(self, key: str, value: Any, *, ttl: float | None = None) -> None:
        if len(self._entries) >= self._max_entries and key not in self._entries:
            # Drop the oldest entry (dicts keep insertion order).
            self._entries.pop(next(iter(self._entries)))
        ttl = self._default_ttl if ttl is None else ttl
        expires_at = time.monotonic() + ttl if ttl is not None else None
        self._entries[key] = (value, expires_at)

    async def delete(self, key: str) -> None:
        self._entries.pop(key, None)

    async def clear(self) -> None:
        self._entries.clear()


class NullCache:
    """Never remembers anything, for processes that must always see the current data (the API)."""

    async def get(self, key: str) -> Any | None:
        return None

    async def set(self, key: str, value: Any, *, ttl: float | None = None) -> None:
        return None

    async def delete(self, key: str) -> None:
        return None
