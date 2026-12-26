"""Client for third-party JSON APIs, shared by every command that shows outside data.

One :class:`ExternalApi` per service. It caches answers, asks once when several people want the
same thing, obeys rate limits and stops calling a service that is down.
"""

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable, Mapping
from typing import Any
from urllib.parse import urlencode
from weakref import WeakValueDictionary

import httpx

from abbybot_core.cache import Cache
from abbybot_core.errors import (
    ExternalNotFoundError,
    ExternalRejectedError,
    ExternalUnavailableError,
)

log = logging.getLogger(__name__)

TIMEOUT = 8.0  # for the whole answer, in seconds
MAX_BYTES = 2 * 1024 * 1024
KEEP_OLD = 24 * 3600.0  # how long an old answer may stand in for a failing service
FAILURES_TO_PAUSE = 5  # in a row
PAUSE = 60.0
DEFAULT_RETRY_AFTER = 30.0
MAX_RETRY_AFTER = 3600.0

type Params = Mapping[str, str | int]


class ExternalApi:
    def __init__(
        self,
        http: httpx.AsyncClient,
        cache: Cache,
        *,
        name: str,
        base_url: str,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        """``name`` is shown to users when the service fails, and prefixes the cache keys."""
        self.name = name
        self._http = http
        self._cache = cache
        self._base_url = base_url.rstrip("/")
        self._headers = {"User-Agent": "AbbyBot", "Accept": "application/json", **(headers or {})}
        self._locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()
        self._failures = 0
        self._paused_until = 0.0

    async def get_json(self, path: str, params: Params | None = None, *, ttl: float = 0) -> Any:
        """GET ``path``. ``ttl``: seconds to reuse the answer (0 = never, for random content).

        Raises :class:`ExternalNotFoundError` or :class:`ExternalUnavailableError`.
        """
        key = f"{path}?{urlencode(sorted((params or {}).items()))}"
        return await self._cached(key, lambda: self._fetch("GET", path, params=params), ttl)

    async def post_json(self, path: str, body: Any, *, ttl: float = 0) -> Any:
        """Like ``get_json``, for services that take their questions as JSON (GraphQL)."""
        key = f"{path} {json.dumps(body, sort_keys=True)}"
        return await self._cached(key, lambda: self._fetch("POST", path, json=body), ttl)

    async def _cached(self, key: str, fetch: Callable[[], Awaitable[Any]], ttl: float) -> Any:
        if ttl <= 0:
            return await fetch()
        key = f"external:{self.name}:{key}"
        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:
            copy = await self._cache.get(key)
            if copy is not None and time.monotonic() - copy["at"] < ttl:
                return copy["data"]
            try:
                data = await fetch()
            except ExternalUnavailableError:
                if copy is None:
                    raise
                return copy["data"]
            await self._cache.set(
                key, {"at": time.monotonic(), "data": data}, ttl=max(ttl, KEEP_OLD)
            )
            return data

    async def _fetch(self, method: str, path: str, **options: Any) -> Any:
        if time.monotonic() < self._paused_until:
            raise ExternalUnavailableError(self.name)
        try:
            async with (
                asyncio.timeout(TIMEOUT),
                self._http.stream(
                    method, self._base_url + path, headers=self._headers, **options
                ) as response,
            ):
                body = await self._read(response)
            data = json.loads(body) if response.is_success else None
        except (httpx.HTTPError, TimeoutError, ValueError) as error:
            # Neither the URL nor the parameters are logged: they may contain an API key.
            self._failed(path, type(error).__name__)
            raise ExternalUnavailableError(self.name) from None

        if response.status_code == 429:
            wait = _retry_after(response)
            self._pause(wait)
            log.warning("%s limits us: quiet for %.0f s", self.name, wait)
            raise ExternalUnavailableError(self.name)
        if response.status_code >= 500:
            self._failed(path, str(response.status_code))
            raise ExternalUnavailableError(self.name)
        self._failures = 0
        if response.status_code == 404:
            raise ExternalNotFoundError(self.name)
        if not response.is_success:  # our mistake (a bad key or request), not an outage
            rejected = ExternalRejectedError(self.name, response.status_code)
            log.error(
                "%s rejected %s: %d",
                *(self.name, path, response.status_code),
                exc_info=rejected,
                extra={"place": self.name},
            )
            raise rejected
        return data

    @staticmethod
    async def _read(response: httpx.Response) -> bytes:
        body = bytearray()
        async for chunk in response.aiter_bytes():
            body += chunk
            if len(body) > MAX_BYTES:
                raise ValueError("answer too large")
        return bytes(body)

    def _failed(self, path: str, reason: str) -> None:
        self._failures += 1
        log.warning("%s failed on %s: %s", self.name, path, reason)
        if self._failures >= FAILURES_TO_PAUSE:
            # After the pause a single failure is enough to pause again.
            self._pause(PAUSE)
            log.warning("%s seems down: not calling it for %.0f s", self.name, PAUSE)

    def _pause(self, seconds: float) -> None:
        self._paused_until = max(self._paused_until, time.monotonic() + seconds)


def _retry_after(response: httpx.Response) -> float:
    try:
        seconds = float(response.headers.get("retry-after", ""))
    except ValueError:  # missing, or given as a date
        return DEFAULT_RETRY_AFTER
    return min(max(seconds, 1.0), MAX_RETRY_AFTER)
