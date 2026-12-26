"""The few Discord REST endpoints the dashboard needs, within Discord's rate limits."""

import asyncio
import logging
import time
from typing import Any

import httpx

from abbybot_api.config import ApiSettings

log = logging.getLogger(__name__)

OAUTH_SCOPES = "identify guilds"
# Short waits are hidden from the user; for longer ones the request fails right away.
MAX_WAIT = 2.0
EVERYTHING = "*"  # limits that stop every request, not just one endpoint


class DiscordError(Exception):
    """Discord is unreachable, rate limiting us or failing."""


class DiscordRateLimitedError(DiscordError):
    """We must not ask again for ``retry_after`` seconds."""

    def __init__(self, message: str, retry_after: float) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class DiscordUnauthorizedError(DiscordError):
    """The user's token expired or was revoked."""


class DiscordNotFoundError(DiscordError):
    """The guild does not exist or AbbyBot is not in it."""


class DiscordClient:
    def __init__(self, settings: ApiSettings, http: httpx.AsyncClient) -> None:
        self._settings = settings
        self._http = http
        self._blocked: dict[str, float] = {}  # endpoint -> when it may be used again
        self._bot_id: str | None = None

    async def _request(self, method: str, path: str, *, who: str = "", **options: Any) -> Any:
        """``who``: whose limit it counts towards, since each token has its own."""
        endpoint = f"{method} {path} {who}"
        await self._wait_for_limit(endpoint)
        try:
            response = await self._http.request(
                method, f"{self._settings.discord_api_url}{path}", **options
            )
        except httpx.HTTPError as error:
            raise DiscordError(f"{method} {path}: {error!r}") from error
        self._note_limit(endpoint, response)
        if response.status_code == 429:
            raise DiscordRateLimitedError(f"{method} {path}: 429", self._time_left(endpoint))
        if response.status_code == 401:
            raise DiscordUnauthorizedError(f"{method} {path}: 401")
        if response.status_code in (403, 404):
            raise DiscordNotFoundError(f"{method} {path}: {response.status_code}")
        if response.is_error:
            raise DiscordError(f"{method} {path}: {response.status_code}")
        return response.json() if response.content else None

    def _time_left(self, endpoint: str) -> float:
        until = max(self._blocked.get(endpoint, 0.0), self._blocked.get(EVERYTHING, 0.0))
        return max(0.0, until - time.monotonic())

    async def _wait_for_limit(self, endpoint: str) -> None:
        while (wait := self._time_left(endpoint)) > 0:
            if wait > MAX_WAIT:
                raise DiscordRateLimitedError(f"{endpoint.rsplit(' ', 1)[0]}: waiting", wait)
            await asyncio.sleep(wait)

    def _note_limit(self, endpoint: str, response: httpx.Response) -> None:
        """Remember until when to stay quiet. Insisting during a limit gets the IP banned."""
        headers = response.headers
        if response.status_code == 429:
            # Without this header it was Cloudflare, which blocks the IP for everything.
            everything = "x-ratelimit-global" in headers or "via" not in headers
            wait = _seconds(headers.get("retry-after"), default=5.0)
            log.warning(
                "Discord rate limit: %s for %.1f s",
                "everything" if everything else endpoint.rsplit(" ", 1)[0],
                wait,
            )
        elif headers.get("x-ratelimit-remaining") == "0":
            everything = False
            wait = _seconds(headers.get("x-ratelimit-reset-after"), default=0.0)
        else:
            return
        now = time.monotonic()
        self._blocked = {key: until for key, until in self._blocked.items() if until > now}
        self._blocked[EVERYTHING if everything else endpoint] = now + wait

    # --- as the user -------------------------------------------------------------------------

    async def exchange_code(self, code: str) -> dict[str, Any]:
        """Trade an authorization code for ``{"access_token", "expires_in", ...}``."""
        token: dict[str, Any] = await self._request(
            "POST",
            "/oauth2/token",
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": self._settings.redirect_uri,
            },
            auth=self._client_auth(),
        )
        return token

    async def revoke_token(self, access_token: str) -> None:
        await self._request(
            "POST", "/oauth2/token/revoke", data={"token": access_token}, auth=self._client_auth()
        )

    async def current_user(self, access_token: str) -> dict[str, Any]:
        user: dict[str, Any] = await self._request(
            "GET",
            "/users/@me",
            who=access_token,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        return user

    async def user_guilds(self, access_token: str) -> list[dict[str, Any]]:
        guilds: list[dict[str, Any]] = await self._request(
            "GET",
            "/users/@me/guilds",
            who=access_token,
            params={"with_counts": "true"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        return guilds

    def _client_auth(self) -> httpx.BasicAuth:
        return httpx.BasicAuth(
            self._settings.discord_client_id,
            self._settings.discord_client_secret.get_secret_value(),
        )

    # --- as the bot --------------------------------------------------------------------------

    async def _as_bot(self, path: str) -> Any:
        token = self._settings.discord_token.get_secret_value()
        try:
            return await self._request("GET", path, headers={"Authorization": f"Bot {token}"})
        except DiscordUnauthorizedError as error:
            # Our own token is wrong: not the user's fault, so never log them out for it.
            raise DiscordError("Discord rejected DISCORD_TOKEN") from error

    async def guild_channels(self, guild_id: int) -> list[dict[str, Any]]:
        channels: list[dict[str, Any]] = await self._as_bot(f"/guilds/{guild_id}/channels")
        return channels

    async def guild_roles(self, guild_id: int) -> list[dict[str, Any]]:
        roles: list[dict[str, Any]] = await self._as_bot(f"/guilds/{guild_id}/roles")
        return roles

    async def bot_member(self, guild_id: int) -> dict[str, Any]:
        if self._bot_id is None:
            self._bot_id = (await self._as_bot("/users/@me"))["id"]
        member: dict[str, Any] = await self._as_bot(f"/guilds/{guild_id}/members/{self._bot_id}")
        return member


def _seconds(value: str | None, *, default: float) -> float:
    try:
        return float(value) if value is not None else default
    except ValueError:
        return default
