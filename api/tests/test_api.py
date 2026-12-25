"""The API with an in-memory session store, a fake guild service and a fake Discord."""

from collections.abc import AsyncIterator
from dataclasses import replace
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from abbybot_api.app import create_app
from abbybot_api.config import ApiSettings
from abbybot_api.deps import SESSION_COOKIE, Context
from abbybot_api.discord import DiscordClient
from abbybot_api.permissions import ALL, POST_EMBEDS, channel_permissions, guild_permissions
from abbybot_api.profiles import profile_from_user
from abbybot_api.sessions import Session
from abbybot_core.guild_config import GuildConfig
from abbybot_core.i18n import Locale
from abbybot_core.services import GuildSettings

WEB = "http://localhost:5173"
ADMIN, PLAIN, NO_BOT = "100", "200", "300"
CHANNEL, LOCKED, ELSEWHERE = "11", "12", "99"


class MemorySessions:
    def __init__(self) -> None:
        self.sessions: dict[str, Session] = {}
        self.guilds: dict[str, list[dict[str, Any]]] = {}
        self.profiles: dict[str, dict[str, Any]] = {}

    async def create(self, session: Session, ttl: int) -> str:
        self.sessions["new"] = session
        return "new"

    async def get(self, session_id: str) -> Session | None:
        return self.sessions.get(session_id)

    async def delete(self, session_id: str) -> None:
        self.sessions.pop(session_id, None)

    async def get_guilds(self, session_id: str) -> list[dict[str, Any]] | None:
        return self.guilds.get(session_id)

    async def set_guilds(self, session_id: str, guilds: list[dict[str, Any]]) -> None:
        self.guilds[session_id] = guilds

    async def get_profile(self, session_id: str) -> dict[str, Any] | None:
        return self.profiles.get(session_id)

    async def set_profile(self, session_id: str, profile: dict[str, Any]) -> None:
        self.profiles[session_id] = profile


class FakeGuilds:
    """Stands in for GuildService: ADMIN and PLAIN have the bot."""

    def __init__(self) -> None:
        self.settings = {
            id_: GuildSettings(id_, Locale.EN, True) for id_ in (int(ADMIN), int(PLAIN))
        }

    async def active_ids(self, guild_ids: Any) -> set[int]:
        return set(guild_ids) & set(self.settings)

    async def get_settings(self, guild_id: int) -> GuildSettings | None:
        return self.settings.get(guild_id)

    async def update(
        self, guild_id: int, *, locale: Any, events_enabled: Any, modules: dict[str, Any]
    ) -> GuildSettings:
        current = self.settings[guild_id]
        self.settings[guild_id] = replace(
            current,
            locale=locale or current.locale,
            events_enabled=current.events_enabled if events_enabled is None else events_enabled,
            config=GuildConfig(**(dict(current.config) | modules)),
        )
        return self.settings[guild_id]


def fake_discord(request: httpx.Request) -> httpx.Response:
    path = request.url.path.removeprefix("/api/v10")
    auth = request.headers.get("authorization", "")
    if auth == "Bearer expired":
        return httpx.Response(401)
    everyone = {"id": ADMIN, "name": "@everyone", "permissions": str(POST_EMBEDS)}
    replies: dict[str, Any] = {
        "/oauth2/token": {"access_token": "good", "expires_in": 604800},
        "/oauth2/token/revoke": {},
        "/users/@me/guilds": [
            {"id": ADMIN, "name": "Mine", "icon": None, "owner": False, "permissions": "8"},
            {"id": PLAIN, "name": "Just a member", "owner": False, "permissions": "2048"},
            {"id": NO_BOT, "name": "Owned", "owner": True, "permissions": "0"},
        ],
        f"/guilds/{ADMIN}/channels": [
            {"id": CHANNEL, "name": "general", "type": 0, "position": 0},
            {
                "id": LOCKED,
                "name": "staff",
                "type": 0,
                "position": 1,
                "permission_overwrites": [{"id": ADMIN, "deny": "1024", "allow": "0"}],
            },
            {"id": "13", "name": "Voice", "type": 2, "position": 2},
        ],
        f"/guilds/{ADMIN}/roles": [
            everyone | {"position": 0, "managed": False},
            {"id": "21", "name": "Fan", "permissions": "0", "position": 1, "managed": False},
            {"id": "22", "name": "Abby", "permissions": "128", "position": 2, "managed": True},
            {"id": "23", "name": "Owner", "permissions": "8", "position": 3, "managed": False},
        ],
        f"/guilds/{ADMIN}/members/1": {"user": {"id": "1", "username": "abbybot"}, "roles": ["22"]},
    }
    if path == "/users/@me":
        name = "abbybot" if auth.startswith("Bot ") else "marie"
        return httpx.Response(200, json={"id": "1", "username": name, "global_name": None})
    return httpx.Response(200, json=replies[path]) if path in replies else httpx.Response(404)


@pytest.fixture
def settings() -> ApiSettings:
    return ApiSettings(
        _env_file=None,  # type: ignore[call-arg]
        database_url="postgresql+asyncpg://user:pass@localhost/db",
        discord_token="token",
        discord_client_id="1",
        discord_client_secret="secret",
        web_url=WEB,
        web_dist_dir=None,
    )


@pytest.fixture
def sessions() -> MemorySessions:
    store = MemorySessions()
    store.sessions["abc"] = Session("7", "marie", None, "good")
    store.sessions["old"] = Session("7", "marie", None, "expired")
    return store


@pytest.fixture
async def client(
    settings: ApiSettings, sessions: MemorySessions
) -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(transport=httpx.MockTransport(fake_discord)) as http:
        guilds: Any = FakeGuilds()
        context = Context(settings, DiscordClient(settings, http), sessions, guilds)
        app = create_app(settings, context)
        app.state.context = context  # ASGITransport does not run the lifespan
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url=WEB, headers={"Origin": WEB}
        ) as browser:
            yield browser


@pytest.fixture
def logged_in(client: httpx.AsyncClient) -> httpx.AsyncClient:
    client.cookies.set(SESSION_COOKIE, "abc")
    return client


# --- login ---------------------------------------------------------------------------------------


async def test_login_round_trip(client: httpx.AsyncClient) -> None:
    started = await client.get("/api/auth/login")
    query = parse_qs(urlparse(started.headers["location"]).query)
    assert query["redirect_uri"] == [f"{WEB}/api/auth/callback"]
    assert query["scope"] == ["identify guilds"]

    done = await client.get("/api/auth/callback", params={"code": "x", "state": query["state"][0]})
    assert done.headers["location"] == f"{WEB}/servers"
    session_cookie = next(
        c for c in done.headers.get_list("set-cookie") if c.startswith(SESSION_COOKIE)
    )
    assert "HttpOnly" in session_cookie and "SameSite=lax" in session_cookie
    assert (await client.get("/api/me")).json()["name"] == "marie"


@pytest.mark.parametrize("state", ["forged", ""])
async def test_login_rejects_a_foreign_state(
    client: httpx.AsyncClient, sessions: MemorySessions, state: str
) -> None:
    await client.get("/api/auth/login")
    response = await client.get("/api/auth/callback", params={"code": "x", "state": state})
    assert response.headers["location"].endswith("error=login_failed")
    assert "new" not in sessions.sessions


async def test_logout(logged_in: httpx.AsyncClient) -> None:
    assert (await logged_in.post("/api/auth/logout")).status_code == 204
    logged_in.cookies.set(SESSION_COOKIE, "abc")
    assert (await logged_in.get("/api/me")).status_code == 401


async def test_expired_discord_token_ends_the_session(
    client: httpx.AsyncClient, sessions: MemorySessions
) -> None:
    client.cookies.set(SESSION_COOKIE, "old")
    assert (await client.get("/api/guilds")).status_code == 401
    assert "old" not in sessions.sessions


# --- access --------------------------------------------------------------------------------------


@pytest.mark.parametrize("path", ["/api/me", "/api/guilds", f"/api/guilds/{ADMIN}"])
async def test_login_is_required(client: httpx.AsyncClient, path: str) -> None:
    assert (await client.get(path)).status_code == 401


async def test_only_administered_guilds_are_listed(logged_in: httpx.AsyncClient) -> None:
    guilds = (await logged_in.get("/api/guilds")).json()
    assert [(g["id"], g["has_bot"]) for g in guilds] == [(ADMIN, True), (NO_BOT, False)]


async def test_guilds_of_others_cannot_be_read_or_changed(logged_in: httpx.AsyncClient) -> None:
    assert (await logged_in.get(f"/api/guilds/{PLAIN}")).status_code == 404
    response = await logged_in.patch(f"/api/guilds/{PLAIN}/settings", json={"locale": "es"})
    assert response.status_code == 404


async def test_requests_from_other_sites_are_rejected(logged_in: httpx.AsyncClient) -> None:
    for headers in ({"Origin": "https://evil.example"}, {"Origin": ""}):
        response = await logged_in.patch(
            f"/api/guilds/{ADMIN}/settings", json={"locale": "es"}, headers=headers
        )
        assert response.status_code == 403


# --- configuration -------------------------------------------------------------------------------


async def test_guild_detail(logged_in: httpx.AsyncClient) -> None:
    detail = (await logged_in.get(f"/api/guilds/{ADMIN}")).json()
    assert {c["id"]: c["writable"] for c in detail["channels"]} == {
        CHANNEL: True,
        LOCKED: False,
        "13": False,
    }
    assert {r["id"]: r["assignable"] for r in detail["roles"]} == {
        "23": False,
        "22": False,
        "21": True,
    }
    assert detail["missing_permissions"] == ["manage_roles"]


async def test_guild_without_the_bot(logged_in: httpx.AsyncClient) -> None:
    response = await logged_in.get(f"/api/guilds/{NO_BOT}")
    assert (response.status_code, response.json()["detail"]) == (404, "bot_not_in_guild")


async def test_partial_updates(logged_in: httpx.AsyncClient) -> None:
    url = f"/api/guilds/{ADMIN}/settings"
    welcome = {"enabled": True, "channel_id": CHANNEL, "message": "Hi"}
    assert (await logged_in.patch(url, json={"welcome": welcome})).status_code == 200
    result = (await logged_in.patch(url, json={"locale": "es", "events_enabled": False})).json()
    assert (result["locale"], result["events_enabled"]) == ("es", False)
    assert result["modules"]["welcome"]["channel_id"] == CHANNEL


@pytest.mark.parametrize(
    ("patch", "code"),
    [
        ({"welcome": {"enabled": True, "channel_id": ELSEWHERE}}, "unknown_channel"),
        ({"log_voice": {"enabled": True, "channel_id": "13"}}, "unknown_channel"),
        ({"goodbye": {"enabled": True}}, "channel_required"),
        ({"autorole": {"enabled": True, "role_ids": ["23"]}}, "role_not_assignable"),
        ({"autorole": {"enabled": True, "role_ids": []}}, "roles_required"),
        ({"log_voice": {"events": ["moderation.ban"]}}, "unknown_event"),
        ({"welcome": {"message": "x" * 1501}}, "invalid_data"),
        ({"owner_id": 1}, "invalid_data"),
    ],
)
async def test_invalid_settings(
    logged_in: httpx.AsyncClient, patch: dict[str, Any], code: str
) -> None:
    response = await logged_in.patch(f"/api/guilds/{ADMIN}/settings", json=patch)
    assert (response.status_code, response.json()["detail"]) == (422, code)


async def test_role_styles_and_bot_profile(logged_in: httpx.AsyncClient) -> None:
    detail = (await logged_in.get(f"/api/guilds/{ADMIN}")).json()
    fan = next(r for r in detail["roles"] if r["id"] == "21")
    assert (fan["colors"], fan["emoji"]) == ([], None)
    assert detail["bot"]["id"] == "1"


def test_profile_extras() -> None:
    user: dict[str, Any] = {
        "id": "7",
        "username": "marie",
        "avatar_decoration_data": {"asset": "a_deco", "sku_id": "1"},
        "collectibles": {"nameplate": {"asset": "nameplates/x/", "palette": "cobalt"}},
        "primary_guild": {
            "identity_guild_id": "9",
            "identity_enabled": True,
            "tag": "BTR",
            "badge": "b",
        },
    }
    profile = profile_from_user(user)
    assert profile.decoration == "a_deco"
    assert profile.nameplate is not None and profile.nameplate.palette == "cobalt"
    assert profile.tag is not None and profile.tag.text == "BTR"

    user["primary_guild"]["identity_enabled"] = False  # the user hid the tag
    user |= {"collectibles": None, "avatar_decoration_data": None}
    plain = profile_from_user(user)
    assert (plain.tag, plain.nameplate, plain.decoration) == (None, None, None)


async def test_meta_is_public(client: httpx.AsyncClient) -> None:
    data = (await client.get("/api/meta")).json()
    assert "permissions=" in data["invite_url"]
    assert len(data["log_categories"]) == 5


# --- permissions and static files ----------------------------------------------------------------


def test_channel_overwrites_apply_in_order() -> None:
    channel = {
        "permission_overwrites": [
            {"id": "1", "deny": str(POST_EMBEDS), "allow": "0"},  # @everyone
            {"id": "5", "deny": "0", "allow": str(POST_EMBEDS)},  # a role gives it back
        ]
    }
    assert channel_permissions(0, 1, "9", ["5"], channel) == POST_EMBEDS
    assert channel_permissions(POST_EMBEDS, 1, "9", [], channel) == 0
    admin = guild_permissions(1, ["5"], [{"id": "5", "permissions": "8"}])
    assert admin == channel_permissions(admin, 1, "9", ["5"], channel) == ALL


async def test_dashboard_files(settings: ApiSettings, tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("app")
    (tmp_path / "secret.txt").write_text("secret")
    app = create_app(settings.model_copy(update={"web_dist_dir": dist}))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url=WEB) as browser:
        assert (await browser.get("/servers/1/welcome")).text == "app"
        assert (await browser.get("/%2e%2e/secret.txt")).text == "app"
        assert (await browser.get("/api/nope")).status_code == 404
