"""Application factory."""

import logging
import math
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from html import escape
from pathlib import Path

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from redis.asyncio import Redis

from abbybot_api import account, admin, auth, guilds, public
from abbybot_api.alerts import WebhookAlerts
from abbybot_api.config import ApiSettings
from abbybot_api.deps import SESSION_COOKIE, Context
from abbybot_api.directory import Directory
from abbybot_api.discord import (
    DiscordClient,
    DiscordError,
    DiscordNotFoundError,
    DiscordRateLimitedError,
    DiscordUnauthorizedError,
)
from abbybot_api.gate import RedisGate
from abbybot_api.health import LiveHealth
from abbybot_api.sessions import RedisSessionStore
from abbybot_api.snapshots import RedisSnapshotStore
from abbybot_core.cache import NullCache
from abbybot_core.chores import RedisChores
from abbybot_core.db import Database
from abbybot_core.deliveries import RedisDeliveries
from abbybot_core.departures import RedisDepartures
from abbybot_core.errors import GuildNotRegisteredError, UserOptedOutError
from abbybot_core.requests import BotOfflineError
from abbybot_core.samples import RedisSamples
from abbybot_core.services import (
    AdminService,
    GuildService,
    OperationsService,
    OversightService,
    TelemetryService,
    UserService,
    WarningService,
)
from abbybot_core.signals import RedisSignals
from abbybot_core.status import RedisStatusBoard
from abbybot_core.telemetry import Telemetry

log = logging.getLogger(__name__)

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data: https://cdn.discordapp.com; "
        "style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
    ),
}


def create_app(settings: ApiSettings, context: Context | None = None) -> FastAPI:
    """Build the app. Tests pass their own ``context``; otherwise it connects at startup."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if context is not None:
            app.state.context = context
            yield
            return
        database = Database.connect(settings.database_url, echo=settings.database_echo)
        telemetry = Telemetry(database, "api")
        telemetry.start()
        try:
            async with (
                Redis.from_url(settings.redis_url) as redis,
                httpx.AsyncClient(timeout=10) as http,
            ):
                await redis.ping()  # fail fast: there are no sessions without Redis
                discord = DiscordClient(settings, http)
                status = RedisStatusBoard(redis)
                health = LiveHealth(settings, database, redis)
                errors = TelemetryService(database)
                alerts = WebhookAlerts(
                    settings, http, health=health, status=status, telemetry=errors
                )
                app.state.context = Context(
                    settings=settings,
                    discord=discord,
                    directory=Directory(discord, RedisSnapshotStore(redis)),
                    sessions=RedisSessionStore(redis),
                    guilds=GuildService(database, NullCache(), RedisSignals(redis)),
                    deliveries=RedisDeliveries(redis),
                    samples=RedisSamples(redis),
                    status=status,
                    departures=RedisDepartures(redis),
                    warnings=WarningService(database),
                    users=UserService(database, NullCache(), RedisSignals(redis)),
                    admins=AdminService(database),
                    gate=RedisGate(redis),
                    operations=OperationsService(database),
                    health=health,
                    telemetry=errors,
                    chores=RedisChores(redis),
                    alerts=alerts,
                    oversight=OversightService(database),
                )
                alerts.start()
                try:
                    yield
                finally:
                    await alerts.stop()
        finally:
            await telemetry.stop()
            await database.dispose()

    app = FastAPI(
        title="AbbyBot dashboard",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    @app.middleware("http")
    async def guard(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        # CSRF: browsers always send Origin on requests that change things.
        if request.method not in SAFE_METHODS and request.headers.get("origin") != settings.web_url:
            return JSONResponse({"detail": "bad_origin"}, 403)
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    # Every error body is {"detail": "<code>"}; the dashboard translates the code.
    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, error: RequestValidationError) -> JSONResponse:
        known = {"channel_required", "roles_required"}
        codes = {str(e.get("ctx", {}).get("error", "")) for e in error.errors()}
        return JSONResponse({"detail": next(iter(known & codes), "invalid_data")}, 422)

    @app.exception_handler(DiscordUnauthorizedError)
    async def expired(request: Request, _: Exception) -> JSONResponse:
        session_id = request.cookies.get(SESSION_COOKIE)
        if session_id:
            await request.app.state.context.end_session(session_id)
        return JSONResponse({"detail": "login_required"}, 401)

    @app.exception_handler(DiscordNotFoundError)
    @app.exception_handler(GuildNotRegisteredError)
    async def not_there(_: Request, error: Exception) -> JSONResponse:
        log.info("Guild not reachable: %s", error)
        return JSONResponse({"detail": "bot_not_in_guild"}, 404)

    @app.exception_handler(UserOptedOutError)
    async def opted_out(_: Request, __: Exception) -> JSONResponse:
        return JSONResponse({"detail": "opted_out"}, 409)

    @app.exception_handler(BotOfflineError)
    async def bot_offline(_: Request, __: Exception) -> JSONResponse:
        return JSONResponse({"detail": "bot_offline"}, 503)

    @app.exception_handler(DiscordRateLimitedError)
    async def rate_limited(_: Request, error: DiscordRateLimitedError) -> JSONResponse:
        log.warning("Discord rate limit: %s", error)
        retry_after = {"Retry-After": str(math.ceil(error.retry_after))}
        return JSONResponse({"detail": "discord_rate_limited"}, 503, retry_after)

    @app.exception_handler(DiscordError)
    async def unavailable(_: Request, error: Exception) -> JSONResponse:
        log.warning("Discord request failed: %s", error)
        return JSONResponse({"detail": "discord_unavailable"}, 503)

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(auth.router)
    app.include_router(guilds.router)
    app.include_router(account.router)
    app.include_router(public.router)
    app.include_router(admin.router)
    app.state.public_status = public.PublicStatusCache()
    if settings.web_dist_dir is not None:
        _serve_web(app, settings.web_dist_dir.resolve(), settings.web_url)
    return app


def _serve_web(app: FastAPI, dist: Path, web_url: str) -> None:
    """Serve the built website. Unknown paths get index.html: routing happens in the browser."""

    @app.get("/{path:path}", include_in_schema=False, response_model=None)
    async def web(path: str) -> Response:
        if path.startswith("api/"):
            return JSONResponse({"detail": "not_found"}, 404)
        file = (dist / path).resolve()
        if path and file.is_relative_to(dist) and file.is_file():
            immutable = path.startswith("assets/")  # file names contain a content hash
            cache = "public, max-age=31536000, immutable" if immutable else "no-cache"
            return FileResponse(file, headers={"Cache-Control": cache})
        # Link previews need the full address of their picture, only known here.
        page = (dist / "index.html").read_text(encoding="utf-8")
        page = page.replace('content="/preview.png"', f'content="{escape(web_url)}/preview.png"')
        return HTMLResponse(page, headers={"Cache-Control": "no-cache"})
