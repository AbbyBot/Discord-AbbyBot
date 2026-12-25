"""The few Discord REST endpoints the dashboard needs."""

import logging
from typing import Any

import httpx

from abbybot_api.config import ApiSettings
from abbybot_core.cache import MemoryCache

log = logging.getLogger(__name__)

OAUTH_SCOPES = "identify guilds"
# Channels and roles barely change; this absorbs page reloads and saves.
GUILD_TTL = 15.0


class DiscordError(Exception):
    """Discord is unreachable, rate limiting us or failing."""


class DiscordUnauthorizedError(DiscordError):
    """The user's token expired or was revoked."""


class DiscordNotFoundError(DiscordError):
    """The guild does not exist or AbbyBot is not in it."""


class DiscordClient:
    def __init__(self, settings: ApiSettings, http: httpx.AsyncClient) -> None:
        self._settings = settings
        self._http = http
        self._cache = MemoryCache(default_ttl=GUILD_TTL)

    async def _request(self, method: str, path: str, **options: Any) -> Any:
        try:
            response = await self._http.request(
                method, f"{self._settings.discord_api_url}{path}", **options
            )
        except httpx.HTTPError as error:
            raise DiscordError(f"{method} {path}: {error!r}") from error
        if response.status_code == 401:
            raise DiscordUnauthorizedError(f"{method} {path}: 401")
        if response.status_code in (403, 404):
            raise DiscordNotFoundError(f"{method} {path}: {response.status_code}")
        if response.is_error:
            raise DiscordError(f"{method} {path}: {response.status_code}")
        return response.json() if response.content else None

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
            "GET", "/users/@me", headers={"Authorization": f"Bearer {access_token}"}
        )
        return user

    async def user_guilds(self, access_token: str) -> list[dict[str, Any]]:
        guilds: list[dict[str, Any]] = await self._request(
            "GET",
            "/users/@me/guilds",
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
        cached = await self._cache.get(path)
        if cached is not None:
            return cached
        token = self._settings.discord_token.get_secret_value()
        try:
            result = await self._request("GET", path, headers={"Authorization": f"Bot {token}"})
        except DiscordUnauthorizedError as error:
            # Our own token is wrong: not the user's fault, so never log them out for it.
            raise DiscordError("Discord rejected DISCORD_TOKEN") from error
        await self._cache.set(path, result)
        return result

    async def guild_channels(self, guild_id: int) -> list[dict[str, Any]]:
        channels: list[dict[str, Any]] = await self._as_bot(f"/guilds/{guild_id}/channels")
        return channels

    async def guild_roles(self, guild_id: int) -> list[dict[str, Any]]:
        roles: list[dict[str, Any]] = await self._as_bot(f"/guilds/{guild_id}/roles")
        return roles

    async def bot_member(self, guild_id: int) -> dict[str, Any]:
        bot_user = await self._as_bot("/users/@me")
        member: dict[str, Any] = await self._as_bot(f"/guilds/{guild_id}/members/{bot_user['id']}")
        return member
