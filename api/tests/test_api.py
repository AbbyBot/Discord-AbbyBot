"""The API with an in-memory session store, a fake guild service and a fake Discord."""

import asyncio
from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from abbybot_api.alerts import AlertError
from abbybot_api.app import create_app
from abbybot_api.config import ApiSettings
from abbybot_api.deps import SESSION_COOKIE, Context
from abbybot_api.directory import Directory
from abbybot_api.discord import DiscordClient
from abbybot_api.gate import ATTEMPTS
from abbybot_api.profiles import profile_from_user
from abbybot_api.sessions import Session
from abbybot_core.chores import LastCleanup
from abbybot_core.deliveries import Delivery, DeliveryProblem
from abbybot_core.departures import Departure
from abbybot_core.errors import UserOptedOutError
from abbybot_core.guild_config import GuildConfig
from abbybot_core.i18n import Locale
from abbybot_core.permissions import (
    ALL,
    NEEDED,
    POST_EMBEDS,
    channel_permissions,
    guild_permissions,
)
from abbybot_core.requests import BotOfflineError
from abbybot_core.samples import SampleKind
from abbybot_core.services import (
    Action,
    ActionEntry,
    ActionOutcome,
    Actor,
    AdminAccount,
    AffectedServer,
    BlockedServer,
    CleanupReport,
    CommandTotals,
    ErrorSummary,
    GuildSettings,
    ImageJobTotals,
    ServerSummary,
    Totals,
    WarningEntry,
)
from abbybot_core.status import BotStatus

WEB = "http://localhost:5173"
ADMIN, PLAIN, NO_BOT = "100", "200", "300"
CHANNEL, LOCKED, ELSEWHERE = "11", "12", "99"


class MemorySessions:
    def __init__(self) -> None:
        self.sessions: dict[str, Session] = {}

    async def create(self, session: Session, ttl: int) -> str:
        self.sessions["new"] = session
        return "new"

    async def get(self, session_id: str) -> Session | None:
        return self.sessions.get(session_id)

    async def delete(self, session_id: str) -> None:
        self.sessions.pop(session_id, None)


class MemoryStore:
    """Copies never expire here; tests age them with ``age``."""

    def __init__(self) -> None:
        self.values: dict[str, Any] = {}

    async def get(self, key: str) -> Any | None:
        return self.values.get(key)

    async def set(self, key: str, value: Any, ttl: int) -> None:
        self.values[key] = value

    async def delete(self, *keys: str) -> None:
        for key in keys:
            self.values.pop(key, None)

    async def claim(self, key: str, seconds: int) -> int:
        if key in self.values:
            return seconds
        self.values[key] = 1
        return 0

    def age(self, seconds: int) -> None:
        for value in self.values.values():
            if isinstance(value, dict):
                value["at"] -= seconds


class Discord:
    """Counts what reaches the fake Discord, and can make it answer 429."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.limited: httpx.Response | None = None

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request.url.path.removeprefix("/api/v10"))
        return self.limited or fake_discord(request)


class FakeGuilds:
    """Stands in for GuildService: ADMIN and PLAIN have the bot."""

    async def totals(self) -> tuple[int, int]:
        return 2, 170

    def __init__(self) -> None:
        self.actors: list[Actor] = []
        self.settings = {
            id_: GuildSettings(id_, Locale.EN, True) for id_ in (int(ADMIN), int(PLAIN))
        }

    async def active_ids(self, guild_ids: Any) -> set[int]:
        return set(guild_ids) & set(self.settings)

    async def get_settings(self, guild_id: int) -> GuildSettings | None:
        return self.settings.get(guild_id)

    async def update(
        self, guild_id: int, *, locale: Any, events_enabled: Any, modules: Any, actor: Actor
    ) -> GuildSettings:
        self.actors.append(actor)
        current = self.settings[guild_id]
        self.settings[guild_id] = replace(
            current,
            locale=locale or current.locale,
            events_enabled=current.events_enabled if events_enabled is None else events_enabled,
            config=GuildConfig(**(dict(current.config) | modules)),
        )
        return self.settings[guild_id]


class FakeBot:
    """Stands in for the bot: its test messages and its delivery problems."""

    def __init__(self) -> None:
        self.result = Delivery.SENT
        self.asked: list[tuple[int, int, SampleKind]] = []
        self.failing = {"welcome", "goodbye"}
        self.status: BotStatus | None = BotStatus(43)
        self.departure = Departure.LEFT
        self.offline = False
        self.departures: list[tuple[Any, ...]] = []
        self.removed: list[tuple[int, int]] = []

    async def send(self, guild_id: int, user_id: int, kind: Any, locale: Any, config: Any) -> Any:
        self.asked.append((guild_id, user_id, kind))
        return self.result

    async def record(self, guild_id: int, module: str, result: Delivery) -> None: ...

    async def read(self) -> BotStatus | None:
        return self.status

    async def announce(self, status: BotStatus) -> None: ...

    async def withdraw(self) -> None: ...

    async def latest(self, guild_id: int) -> list[WarningEntry]:
        at = datetime(2026, 12, 25, tzinfo=UTC)
        return [WarningEntry(3, 2**60, "ryo", None, None, "spam", at)]

    async def remove(self, guild_id: int, warning_id: int) -> None:
        self.removed.append((guild_id, warning_id))

    async def leave(self, *request: Any) -> Departure:
        self.departures.append(request)
        return self.departure

    async def expel(self, *request: Any, **options: Any) -> Departure:
        if self.offline:
            raise BotOfflineError
        self.departures.append((*request, options))
        return self.departure

    async def problems(self, guild_id: int) -> list[DeliveryProblem]:
        return [DeliveryProblem(m, Delivery.FORBIDDEN, 1.0) for m in sorted(self.failing)]

    async def clear(self, guild_id: int, modules: Any) -> None:
        self.failing -= set(modules)


class FakeUsers:
    def __init__(self) -> None:
        self.birthday: date | None = None
        self.taking_part = True

    async def participates(self, _: int) -> bool:
        return self.taking_part

    async def get_birthday(self, _: int) -> date | None:
        return self.birthday

    async def set_birthday(self, user_id: int, birthday: date | None) -> None:
        if not self.taking_part:
            raise UserOptedOutError(user_id)
        self.birthday = birthday

    async def opt_out(self, _: int) -> None:
        self.birthday, self.taking_part = None, False

    async def opt_in(self, _: int) -> None:
        self.taking_part = True


class FakePanel:
    """The people on the list of the internal panel, and what it shows."""

    PAGE = 50
    PASSWORD = "correct horse battery"

    def __init__(self) -> None:
        self.stamps = {7: "first"}  # marie, the logged-in user
        self.opened: dict[str, str] = {}
        self.attempts = 0
        self.cleanup: LastCleanup | None = None
        self.enabled = self.discord_answers = True  # the alerts
        self.tests = 0
        self.left_at: datetime | None = None
        self.done: list[Any] = []
        self.blocks: set[int] = set()

    def context(self) -> dict[str, Any]:
        names = "admins gate operations health telemetry chores alerts oversight"
        return dict.fromkeys(names.split(), self)

    async def get(self, user_id: int) -> AdminAccount | None:
        stamp = self.stamps.get(user_id)
        return None if stamp is None else AdminAccount(user_id, "a@b.cl", stamp, None)

    async def check_password(self, user_id: int, password: str) -> bool:
        return password == self.PASSWORD

    async def open(self, session_id: str, stamp: str) -> None:
        self.opened[session_id] = stamp

    async def is_open(self, session_id: str, stamp: str) -> bool:
        return self.opened.get(session_id) == stamp

    async def close(self, session_id: str) -> None:
        self.opened.pop(session_id, None)

    async def attempt(self, user_id: str) -> int:
        self.attempts += 1
        return 0 if self.attempts <= ATTEMPTS else 60

    async def forgive(self, user_id: str) -> None:
        self.attempts = 0

    async def check(self) -> dict[str, bool]:
        return {"worker": True, "storage": False}

    async def totals(self) -> Totals:
        return Totals(2, 170, 1, 0, {"en": 1, "es": 1})

    async def errors_lately(self) -> int:
        return 3

    async def errors(self, **asked: Any) -> tuple[int, list[ErrorSummary]]:
        at = datetime(2026, 12, 25, tzinfo=UTC)
        text = ("X7K2QF", "bot", "/weather", "KeyError", None, "x.py:1 in y", "KeyError", "1.0.0")
        return 1, [ErrorSummary(*text, 4, at, at, [AffectedServer(2**60, "Home", 4)])]

    async def image_jobs(self) -> ImageJobTotals:
        return ImageJobTotals(1, 0, 8, {"invalid_image": 2}, 1.5)

    async def last_cleanup(self) -> LastCleanup | None:
        return self.cleanup

    async def test(self) -> None:
        if not self.discord_answers:
            raise AlertError("404")
        self.tests += 1

    async def server(self, guild_id: int) -> ServerSummary | None:
        (server,) = (await self.servers())[1]
        return replace(server, left_at=self.left_at) if guild_id == server.id else None

    async def blocked_among(self, guild_ids: list[int]) -> set[int]:
        return self.blocks & set(guild_ids)

    async def blocked(self) -> list[BlockedServer]:
        at = datetime(2026, 12, 25, tzinfo=UTC)
        return [BlockedServer(id_, "Home", "spam", at) for id_ in self.blocks]

    async def begin(self, action: Action, **what: Any) -> int:
        if action is Action.BLOCK:
            self.blocks.add(what["guild_id"])
        self.done.append((action.value, what["admin_id"], what["guild_name"], what["reason"]))
        return 1

    async def finish(self, action_id: int, outcome: ActionOutcome) -> None:
        self.done.append(outcome.value)

    async def unblock(self, guild_id: int, *, admin_id: int, admin_name: str) -> bool:
        blocked = guild_id in self.blocks
        self.blocks.discard(guild_id)
        return blocked

    async def history(self, page: int) -> tuple[int, list[ActionEntry]]:
        at = datetime(2026, 12, 25, tzinfo=UTC)
        return 1, [ActionEntry(1, 7, "marie", "block", "done", 2**60, "Home", "spam", at)]

    async def commands(self, days: int) -> list[CommandTotals]:
        return [CommandTotals("weather", days, 2, 1)]

    async def servers(self, **asked: Any) -> tuple[int, list[ServerSummary]]:
        at = datetime(2026, 12, 25, tzinfo=UTC)
        return 1, [ServerSummary(2**60, "Home", 2**61, 170, "es", at, None, ["welcome"])]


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
def store() -> MemoryStore:
    return MemoryStore()


@pytest.fixture
def discord() -> Discord:
    return Discord()


@pytest.fixture
def abbybot() -> FakeBot:
    return FakeBot()


@pytest.fixture
def panel() -> FakePanel:
    return FakePanel()


@pytest.fixture
async def client(
    settings: ApiSettings,
    sessions: MemorySessions,
    store: MemoryStore,
    discord: Discord,
    abbybot: FakeBot,
    panel: FakePanel,
) -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(transport=httpx.MockTransport(discord)) as http:
        guilds: Any = FakeGuilds()
        users: Any = FakeUsers()
        api = DiscordClient(settings, http)
        bot = (abbybot,) * 5  # deliveries, samples, status, departures and warnings
        context = Context(
            *(settings, api, Directory(api, store), sessions, guilds, *bot, users),
            **panel.context(),
        )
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


@pytest.mark.parametrize(
    "path", ["/api/me", "/api/me/settings", "/api/status", "/api/guilds", f"/api/guilds/{ADMIN}"]
)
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
    assert detail["missing_permissions"] == [name for name in NEEDED if name != "view_audit_log"]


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


# --- caching, rate limits and manual sync --------------------------------------------------------

LIMITED = httpx.Response(429, headers={"Retry-After": "60", "Via": "1.1 google"}, json={})


async def test_discord_is_asked_once(logged_in: httpx.AsyncClient, discord: Discord) -> None:
    paths = ["/api/me", "/api/status", "/api/guilds", f"/api/guilds/{ADMIN}"]
    await asyncio.gather(*(logged_in.get(path) for path in paths * 5))
    first = len(discord.calls)
    assert sorted(set(discord.calls)) == sorted(
        [
            "/users/@me",
            "/users/@me/guilds",
            f"/guilds/{ADMIN}/channels",
            f"/guilds/{ADMIN}/roles",
            f"/guilds/{ADMIN}/members/1",
        ]
    )
    assert first == 6  # /users/@me is asked as the user and as the bot
    await logged_in.patch(f"/api/guilds/{ADMIN}/settings", json={"autorole": {"enabled": False}})
    for path in paths:
        await logged_in.get(path)
    assert len(discord.calls) == first


async def test_old_copies_are_used_while_discord_limits_us(
    logged_in: httpx.AsyncClient, discord: Discord, store: MemoryStore
) -> None:
    url = f"/api/guilds/{ADMIN}"
    before = (await logged_in.get(url)).json()
    store.age(3600)
    discord.limited = LIMITED
    discord.calls.clear()
    assert (await logged_in.get(url)).json() == before
    asked = len(discord.calls)
    assert asked == 4  # one attempt each...
    await logged_in.get(url)
    assert len(discord.calls) == asked  # ...and then silence until Retry-After passes


async def test_rate_limit_without_a_copy(logged_in: httpx.AsyncClient, discord: Discord) -> None:
    discord.limited = LIMITED
    response = await logged_in.get("/api/guilds")
    assert (response.status_code, response.json()["detail"]) == (503, "discord_rate_limited")
    assert response.headers["retry-after"] == "60"


async def test_limits_without_via_stop_everything(
    logged_in: httpx.AsyncClient, discord: Discord
) -> None:
    discord.limited = httpx.Response(429, headers={"Retry-After": "60"})
    await logged_in.get("/api/guilds")
    await logged_in.get("/api/me")
    assert discord.calls == ["/users/@me/guilds"]


async def test_lost_access_is_not_covered_by_old_copies(
    client: httpx.AsyncClient, sessions: MemorySessions, store: MemoryStore
) -> None:
    client.cookies.set(SESSION_COOKIE, "old")
    store.values["guilds:old"] = {"at": 0, "data": [{"id": ADMIN, "name": "Mine"}]}
    assert (await client.get("/api/guilds")).status_code == 401
    assert "guilds:old" not in store.values and "old" not in sessions.sessions


async def test_sync_asks_again_but_not_too_often(
    logged_in: httpx.AsyncClient, discord: Discord, store: MemoryStore
) -> None:
    await logged_in.get("/api/guilds")
    store.age(10)
    discord.calls.clear()
    account = (await logged_in.post("/api/sync")).json()
    assert (account["user"]["username"], len(account["guilds"])) == ("marie", 2)
    assert discord.calls == ["/users/@me", "/users/@me/guilds"]

    # The wait is per user: syncing a server right after is refused too.
    refused = await logged_in.post(f"/api/guilds/{ADMIN}/sync")
    assert (refused.status_code, refused.json()["detail"]) == (429, "sync_cooldown")
    assert int(refused.headers["retry-after"]) > 0
    assert len(discord.calls) == 2


async def test_guild_sync(
    logged_in: httpx.AsyncClient, discord: Discord, store: MemoryStore
) -> None:
    await logged_in.get(f"/api/guilds/{ADMIN}")
    store.age(10)
    discord.calls.clear()
    assert (await logged_in.post(f"/api/guilds/{PLAIN}/sync")).status_code == 404
    assert discord.calls == []
    detail = (await logged_in.post(f"/api/guilds/{ADMIN}/sync")).json()
    assert len(detail["channels"]) == 3
    assert len(discord.calls) == 4


async def test_failed_sync_says_so(
    logged_in: httpx.AsyncClient, discord: Discord, store: MemoryStore
) -> None:
    await logged_in.get("/api/guilds")
    store.age(10)
    discord.limited = LIMITED
    assert (await logged_in.post("/api/sync")).json()["detail"] == "discord_rate_limited"
    assert (await logged_in.get("/api/guilds")).status_code == 200  # the copy is still there


# --- test messages and delivery problems ---------------------------------------------------------

TEST_URL = f"/api/guilds/{ADMIN}/test"


def test_body(kind: str = "goodbye", **config: Any) -> dict[str, Any]:
    module = "welcome" if kind == "welcome_dm" else kind
    config = config or {"enabled": True, "channel_id": CHANNEL}
    return {"kind": kind, "locale": "es", "settings": {module: config}}


test_body.__test__ = False  # type: ignore[attr-defined]


async def test_test_message(logged_in: httpx.AsyncClient, abbybot: FakeBot) -> None:
    assert (await logged_in.post(TEST_URL, json=test_body())).status_code == 204
    assert abbybot.asked == [(int(ADMIN), 7, SampleKind.GOODBYE)]
    again = await logged_in.post(TEST_URL, json=test_body())
    assert (again.status_code, again.json()["detail"]) == (429, "test_cooldown")


@pytest.mark.parametrize(
    ("body", "code"),
    [
        (test_body(enabled=True, channel_id=ELSEWHERE), "unknown_channel"),
        (test_body(enabled=False, channel_id=ELSEWHERE), "invalid_data"),
        (test_body("welcome_dm", dm_enabled=False), "invalid_data"),
        (test_body("nope"), "invalid_data"),
        ({"kind": "welcome", "locale": "es", "settings": {}}, "invalid_data"),
    ],
)
async def test_test_messages_only_go_to_own_channels(
    logged_in: httpx.AsyncClient, abbybot: FakeBot, body: dict[str, Any], code: str
) -> None:
    response = await logged_in.post(TEST_URL, json=body)
    assert (response.status_code, response.json()["detail"]) == (422, code)
    assert abbybot.asked == []


async def test_test_messages_need_access(logged_in: httpx.AsyncClient, abbybot: FakeBot) -> None:
    response = await logged_in.post(f"/api/guilds/{PLAIN}/test", json=test_body())
    assert response.status_code == 404
    assert (await logged_in.get(f"/api/guilds/{PLAIN}/history")).status_code == 404
    assert abbybot.asked == []


async def test_failed_test_message(logged_in: httpx.AsyncClient, abbybot: FakeBot) -> None:
    abbybot.result = Delivery.FORBIDDEN
    response = await logged_in.post(TEST_URL, json=test_body("welcome_dm", dm_enabled=True))
    assert (response.status_code, response.json()["detail"]) == (409, "test_dm_closed")


async def test_problems_are_shown_until_the_module_is_saved(logged_in: httpx.AsyncClient) -> None:
    detail = (await logged_in.get(f"/api/guilds/{ADMIN}")).json()
    assert [p["module"] for p in detail["problems"]] == ["goodbye", "welcome"]
    patch = {"goodbye": {"enabled": True, "channel_id": CHANNEL}}
    await logged_in.patch(f"/api/guilds/{ADMIN}/settings", json=patch)
    detail = (await logged_in.get(f"/api/guilds/{ADMIN}")).json()
    assert [p["module"] for p in detail["problems"]] == ["welcome"]


async def test_bot_status(logged_in: httpx.AsyncClient, abbybot: FakeBot) -> None:
    assert (await logged_in.get("/api/status")).json() == {"online": True, "latency_ms": 43}
    abbybot.status = None
    assert (await logged_in.get("/api/status")).json() == {"online": False, "latency_ms": None}


async def test_public_status(client: httpx.AsyncClient, abbybot: Any) -> None:
    abbybot.status = BotStatus(latency_ms=43)
    expected = {"online": True, "latency_ms": 43, "servers": 2, "members": 170}
    assert (await client.get("/api/public/status")).json() == expected
    abbybot.status = None  # kept for a moment, so visitors do not reach the database
    assert (await client.get("/api/public/status")).json() == expected


# --- the user's own data -------------------------------------------------------------------------


async def test_birthday(logged_in: httpx.AsyncClient) -> None:
    nothing = {"participates": True, "birthday": None}
    assert (await logged_in.get("/api/me/settings")).json() == nothing
    leap = {"birthday": {"day": 29, "month": 2}}
    saved = await logged_in.put("/api/me/birthday", json=leap)
    assert saved.json()["birthday"] == leap["birthday"]
    for day, month in ((31, 4), (0, 1), (1, 13)):
        wrong = {"birthday": {"day": day, "month": month}}
        assert (await logged_in.put("/api/me/birthday", json=wrong)).status_code == 422
    assert (await logged_in.get("/api/me/settings")).json()["birthday"] == leap["birthday"]
    removed = await logged_in.put("/api/me/birthday", json={"birthday": None})
    assert removed.json()["birthday"] is None


async def test_participation(logged_in: httpx.AsyncClient) -> None:
    body = {"birthday": {"day": 1, "month": 1}}
    await logged_in.put("/api/me/birthday", json=body)
    out = await logged_in.put("/api/me/participation", json={"participates": False})
    assert out.json() == {"participates": False, "birthday": None}
    refused = await logged_in.put("/api/me/birthday", json=body)
    assert (refused.status_code, refused.json()["detail"]) == (409, "opted_out")
    back = await logged_in.put("/api/me/participation", json={"participates": True})
    assert back.json() == {"participates": True, "birthday": None}


# --- moderation ----------------------------------------------------------------------------------


async def test_warnings(logged_in: httpx.AsyncClient, abbybot: FakeBot) -> None:
    (warning,) = (await logged_in.get(f"/api/guilds/{ADMIN}/warnings")).json()
    assert (warning["id"], warning["user_id"]) == ("3", str(2**60))
    assert (await logged_in.delete(f"/api/guilds/{ADMIN}/warnings/3")).status_code == 204
    assert abbybot.removed == [(int(ADMIN), 3)]


async def test_warnings_need_access(logged_in: httpx.AsyncClient, abbybot: FakeBot) -> None:
    assert (await logged_in.get(f"/api/guilds/{PLAIN}/warnings")).status_code == 404
    assert (await logged_in.delete(f"/api/guilds/{PLAIN}/warnings/3")).status_code == 404
    assert abbybot.removed == []


@pytest.mark.parametrize("change", [{"ban_at": 0}, {"ban_at": 21}, {"timeout_minutes": 7}])
async def test_invalid_moderation(logged_in: httpx.AsyncClient, change: dict[str, int]) -> None:
    url = f"/api/guilds/{ADMIN}/settings"
    response = await logged_in.patch(url, json={"moderation": change})
    assert response.status_code == 422


# --- removing AbbyBot ----------------------------------------------------------------------------

LEAVE_URL = f"/api/guilds/{ADMIN}/leave"


async def test_leave(
    logged_in: httpx.AsyncClient, abbybot: FakeBot, discord: Discord, store: MemoryStore
) -> None:
    await logged_in.get(f"/api/guilds/{ADMIN}")
    discord.calls.clear()
    store.age(10)
    response = await logged_in.post(LEAVE_URL, json={"reason": "  Too loud "})
    assert response.json() == {"announced": True}
    assert abbybot.departures == [(int(ADMIN), 7, "marie", "Too loud")]
    assert discord.calls == ["/users/@me/guilds"]  # access is checked again, not remembered
    assert f"guild:{ADMIN}" not in store.values

    abbybot.departure = Departure.LEFT_SILENTLY
    response = await logged_in.post(LEAVE_URL, json={"reason": " "})
    assert response.json() == {"announced": False}
    assert abbybot.departures[-1][-1] is None


async def test_leave_is_only_for_administrators(
    logged_in: httpx.AsyncClient, abbybot: FakeBot
) -> None:
    for guild_id in (PLAIN, NO_BOT):
        assert (await logged_in.post(f"/api/guilds/{guild_id}/leave", json={})).status_code == 404
    too_long = await logged_in.post(LEAVE_URL, json={"reason": "x" * 301})
    assert too_long.status_code == 422
    foreign = await logged_in.post(LEAVE_URL, json={}, headers={"Origin": "https://evil.example"})
    assert foreign.status_code == 403
    assert abbybot.departures == []


async def test_failed_leave(logged_in: httpx.AsyncClient, abbybot: FakeBot) -> None:
    abbybot.departure = Departure.FAILED
    response = await logged_in.post(LEAVE_URL, json={})
    assert (response.status_code, response.json()["detail"]) == (409, "leave_failed")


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
        (dist / "index.html").write_text('<meta content="/preview.png">')
        assert (await browser.get("/")).text == f'<meta content="{WEB}/preview.png">'


# --- internal panel ------------------------------------------------------------------------------

PANEL = [
    "/api/admin/overview",
    "/api/admin/servers",
    "/api/admin/errors",
    "/api/admin/commands?days=7",
    "/api/admin/jobs",
    "/api/admin/blocks",
    "/api/admin/history",
]


async def _enter(browser: httpx.AsyncClient, password: str = FakePanel.PASSWORD) -> httpx.Response:
    return await browser.post("/api/admin/session", json={"password": password})


async def test_the_panel_needs_discord_and_then_the_password(logged_in: httpx.AsyncClient) -> None:
    assert (await logged_in.get("/api/admin/session")).json() == {"name": "marie", "open": False}
    for path in PANEL:
        response = await logged_in.get(path)
        assert (response.status_code, response.json()["detail"]) == (403, "admin_locked")
    assert (await _enter(logged_in)).json()["open"] is True
    for path in PANEL:
        assert (await logged_in.get(path)).status_code == 200
    await logged_in.delete("/api/admin/session")
    assert (await logged_in.get(PANEL[0])).status_code == 403


async def test_the_panel_does_not_exist_for_anyone_else(
    logged_in: httpx.AsyncClient, panel: FakePanel
) -> None:
    await _enter(logged_in)
    panel.stamps.clear()  # removed from the list while inside
    for path in ("/api/admin/session", *PANEL):
        assert (await logged_in.get(path)).status_code == 404
    assert (await _enter(logged_in)).status_code == 404


async def test_the_panel_needs_a_session(client: httpx.AsyncClient) -> None:
    for path in ("/api/admin/session", *PANEL):
        assert (await client.get(path)).status_code == 401


async def test_a_new_password_closes_the_panel(
    logged_in: httpx.AsyncClient, panel: FakePanel
) -> None:
    await _enter(logged_in)
    panel.stamps[7] = "second"
    assert (await logged_in.get(PANEL[0])).status_code == 403


async def test_logging_out_closes_the_panel(logged_in: httpx.AsyncClient, panel: FakePanel) -> None:
    await _enter(logged_in)
    await logged_in.post("/api/auth/logout")
    assert not panel.opened


async def test_wrong_passwords_are_limited(logged_in: httpx.AsyncClient) -> None:
    for _ in range(ATTEMPTS):
        response = await _enter(logged_in, "guess")
        assert (response.status_code, response.json()["detail"]) == (403, "wrong_password")
    response = await _enter(logged_in)  # not even the right one
    assert (response.status_code, response.headers["retry-after"]) == (429, "60")


async def test_the_password_only_comes_from_the_website(logged_in: httpx.AsyncClient) -> None:
    response = await logged_in.post(
        "/api/admin/session",
        json={"password": FakePanel.PASSWORD},
        headers={"Origin": "https://evil.example"},
    )
    assert response.status_code == 403


async def test_what_the_panel_shows(logged_in: httpx.AsyncClient) -> None:
    await _enter(logged_in)
    overview = (await logged_in.get("/api/admin/overview")).json()
    assert overview["services"] == {"bot": True, "worker": True, "storage": False}
    assert (overview["servers"], overview["latency_ms"]) == (2, 43)
    (server,) = (await logged_in.get("/api/admin/servers")).json()["servers"]
    assert (server["id"], server["owner_id"]) == (str(2**60), str(2**61))  # exact in JavaScript
    assert {p["module"] for p in server["problems"]} == {"welcome", "goodbye"}


async def test_the_panel_shows_errors_and_commands(logged_in: httpx.AsyncClient) -> None:
    await _enter(logged_in)
    assert (await logged_in.get("/api/admin/overview")).json()["errors_lately"] == 3
    (error,) = (await logged_in.get("/api/admin/errors?search=x7k")).json()["errors"]
    assert (error["code"], error["place"], error["count"]) == ("X7K2QF", "/weather", 4)
    assert error["servers"] == [{"id": str(2**60), "name": "Home", "count": 4}]
    totals = (await logged_in.get("/api/admin/commands?days=30")).json()
    assert totals == [{"command": "weather", "done": 30, "refused": 2, "failed": 1}]
    assert (await logged_in.get("/api/admin/commands?days=31")).status_code == 422


async def test_the_panel_shows_the_jobs(logged_in: httpx.AsyncClient, panel: FakePanel) -> None:
    await _enter(logged_in)
    jobs = (await logged_in.get("/api/admin/jobs")).json()
    assert jobs["images"]["failed"] == {"invalid_image": 2}
    assert (jobs["cleanup"], jobs["alerts"]) == (None, True)
    panel.cleanup = LastCleanup(1000.0, CleanupReport(1, 2, 3, 4))
    cleanup = (await logged_in.get("/api/admin/jobs")).json()["cleanup"]
    assert cleanup == {"at": 1000.0, "guilds": 1, "users": 2, "stuck_jobs": 3, "image_jobs": 4}


async def test_alerts_can_be_tested(logged_in: httpx.AsyncClient, panel: FakePanel) -> None:
    async def test() -> int:
        return (await logged_in.post("/api/admin/alerts/test")).status_code

    assert await test() == 403  # locked
    await _enter(logged_in)
    assert await test() == 204
    panel.discord_answers = False
    assert await test() == 502
    panel.enabled = False
    assert await test() == 409
    assert panel.tests == 1


REMOVAL = f"/api/admin/servers/{2**60}/removal"


async def test_removing_from_a_server(
    logged_in: httpx.AsyncClient, panel: FakePanel, abbybot: FakeBot
) -> None:
    body = {"block": False, "reason": " spam ", "message": "Sorry"}
    assert (await logged_in.post(REMOVAL, json=body)).status_code == 403  # locked
    await _enter(logged_in)
    response = await logged_in.post(REMOVAL, json=body)
    assert response.json() == {"left": True, "announced": True}
    # The server gets the message. The reason and the name of the admin stay here.
    assert abbybot.departures == [(2**60, 7, {"announce": True, "message": "Sorry"})]
    assert panel.done == [("remove", 7, "Home", "spam"), "done"]
    assert not panel.blocks


@pytest.mark.parametrize("trouble", ["offline", "failed"])
async def test_a_block_does_not_need_the_bot(
    logged_in: httpx.AsyncClient, panel: FakePanel, abbybot: FakeBot, trouble: str
) -> None:
    await _enter(logged_in)
    abbybot.offline = trouble == "offline"
    abbybot.departure = Departure.FAILED
    response = await logged_in.post(REMOVAL, json={"block": False, "reason": "x"})
    assert response.status_code == (503 if abbybot.offline else 409)
    response = await logged_in.post(REMOVAL, json={"block": True, "reason": "x"})
    assert response.json() == {"left": False, "announced": False}
    assert [step for step in panel.done if isinstance(step, str)] == ["failed", "pending"]
    (server,) = (await logged_in.get("/api/admin/servers")).json()["servers"]
    assert server["blocked"] is True


async def test_blocking_a_server_she_already_left(
    logged_in: httpx.AsyncClient, panel: FakePanel, abbybot: FakeBot
) -> None:
    await _enter(logged_in)
    panel.left_at = datetime(2026, 12, 26, tzinfo=UTC)
    body = {"block": False, "reason": "x"}
    assert (await logged_in.post(REMOVAL, json=body)).status_code == 409
    assert (await logged_in.post(REMOVAL, json=body | {"block": True})).status_code == 200
    assert panel.blocks == {2**60} and not abbybot.departures


async def test_removals_need_a_reason_and_a_known_server(logged_in: httpx.AsyncClient) -> None:
    await _enter(logged_in)
    body = {"block": True, "reason": "x"}
    assert (await logged_in.post(REMOVAL, json=body | {"reason": "  "})).status_code == 422
    for unknown, status in ((5, 404), (2**64, 422)):
        path = f"/api/admin/servers/{unknown}/removal"
        assert (await logged_in.post(path, json=body)).status_code == status


async def test_unblocking(logged_in: httpx.AsyncClient, panel: FakePanel) -> None:
    await _enter(logged_in)
    panel.blocks.add(2**60)
    (server,) = (await logged_in.get("/api/admin/blocks")).json()
    assert (server["id"], server["reason"]) == (str(2**60), "spam")
    path = f"/api/admin/blocks/{2**60}"
    assert (await logged_in.delete(path)).status_code == 204
    assert (await logged_in.delete(path)).status_code == 404
    (entry,) = (await logged_in.get("/api/admin/history")).json()["actions"]
    assert (entry["admin_name"], entry["server_id"]) == ("marie", str(2**60))


async def test_login_returns_to_the_panel(client: httpx.AsyncClient) -> None:
    started = await client.get("/api/auth/login", params={"admin": "true"})
    state = parse_qs(urlparse(started.headers["location"]).query)["state"][0]
    done = await client.get("/api/auth/callback", params={"code": "x", "state": state})
    assert done.headers["location"] == f"{WEB}/admin"
