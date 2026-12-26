"""The internal panel, for the people who run AbbyBot. It only reads.

Two steps: sign in with Discord as someone on the list (``abbybot-admin``), then their password.
For everyone else none of this exists: 404.
"""

import asyncio
import logging
from dataclasses import asdict
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from abbybot_api import __version__
from abbybot_api.alerts import AlertError
from abbybot_api.deps import Context, ContextDep, Login, LoginDep
from abbybot_core.deliveries import Delivery
from abbybot_core.services import AdminAccount, ServerSummary

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin", tags=["admin"])


async def require_account(context: ContextDep, login: LoginDep) -> AdminAccount:
    """Checked on every request, so removing someone takes effect at once."""
    account = await context.admins.get(int(login.session.user_id))
    if account is None:
        raise HTTPException(404, "not_found")
    return account


AccountDep = Annotated[AdminAccount, Depends(require_account)]


async def require_open(context: ContextDep, login: LoginDep, account: AccountDep) -> None:
    if not await context.gate.is_open(login.id, account.stamp):
        raise HTTPException(403, "admin_locked")


OPEN = [Depends(require_open)]


# --- entering ------------------------------------------------------------------------------------


class GateOut(BaseModel):
    name: str
    open: bool


class PasswordIn(BaseModel):
    password: Annotated[str, Field(min_length=1, max_length=200)]


async def _gate(context: Context, login: Login, account: AdminAccount) -> GateOut:
    return GateOut(
        name=login.session.username, open=await context.gate.is_open(login.id, account.stamp)
    )


@router.get("/session")
async def session(context: ContextDep, login: LoginDep, account: AccountDep) -> GateOut:
    return await _gate(context, login, account)


@router.post("/session")
async def enter(
    context: ContextDep, login: LoginDep, account: AccountDep, body: PasswordIn
) -> GateOut:
    user_id = login.session.user_id
    wait = await context.gate.attempt(user_id)
    if wait:
        log.warning("Internal panel: too many wrong passwords from %s", user_id)
        raise HTTPException(429, "too_many_attempts", {"Retry-After": str(wait)})
    if not await context.admins.check_password(account.user_id, body.password):
        log.warning("Internal panel: wrong password from %s", user_id)
        raise HTTPException(403, "wrong_password")
    await context.gate.forgive(user_id)
    await context.gate.open(login.id, account.stamp)
    log.info("Internal panel: %s entered", user_id)
    return await _gate(context, login, account)


@router.delete("/session", status_code=204)
async def close(context: ContextDep, login: LoginDep, account: AccountDep) -> Response:
    await context.gate.close(login.id)
    return Response(status_code=204)


# --- what it shows -------------------------------------------------------------------------------


class OverviewOut(BaseModel):
    version: str
    latency_ms: int | None
    services: dict[str, bool]
    servers: int
    members: int
    joined_lately: int
    left: int
    languages: dict[str, int]
    errors_lately: int


class ServerProblemOut(BaseModel):
    module: str
    reason: Delivery
    at: float


class ServerOut(BaseModel):
    id: str
    name: str
    owner_id: str
    members: int
    locale: str
    joined_at: datetime
    left_at: datetime | None
    modules: list[str]
    problems: list[ServerProblemOut]


class ServersOut(BaseModel):
    total: int
    page_size: int
    servers: list[ServerOut]


@router.get("/overview", dependencies=OPEN)
async def overview(context: ContextDep) -> OverviewOut:
    bot, health, totals, errors_lately = await asyncio.gather(
        context.status.read(),
        context.health.check(),
        context.operations.totals(),
        context.telemetry.errors_lately(),
    )
    return OverviewOut(
        version=__version__,
        latency_ms=bot.latency_ms if bot else None,
        services={"bot": bot is not None, **health},
        servers=totals.servers,
        members=totals.members,
        joined_lately=totals.joined_lately,
        left=totals.left,
        languages=totals.languages,
        errors_lately=errors_lately,
    )


async def _server(context: Context, server: ServerSummary) -> ServerOut:
    problems = await context.deliveries.problems(server.id) if server.left_at is None else []
    return ServerOut(
        id=str(server.id),
        name=server.name,
        owner_id=str(server.owner_id),
        members=server.members,
        locale=server.locale,
        joined_at=server.joined_at,
        left_at=server.left_at,
        modules=server.modules,
        problems=[ServerProblemOut(module=p.module, reason=p.reason, at=p.at) for p in problems],
    )


@router.get("/servers", dependencies=OPEN)
async def servers(
    context: ContextDep,
    search: Annotated[str, Query(max_length=100)] = "",
    left: bool = False,
    page: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> ServersOut:
    total, found = await context.operations.servers(search=search, left=left, page=page)
    return ServersOut(
        total=total,
        page_size=context.operations.PAGE,
        servers=await asyncio.gather(*(_server(context, server) for server in found)),
    )


class _FromCore(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class AffectedServerOut(_FromCore):
    id: Annotated[str, Field(coerce_numbers_to_str=True)]
    name: str
    count: int


class ErrorOut(_FromCore):
    code: str
    source: str
    place: str
    type: str
    detail: str | None
    location: str
    trace: str
    version: str
    count: int
    first_at: datetime
    last_at: datetime
    servers: list[AffectedServerOut]


class ErrorsOut(BaseModel):
    total: int
    page_size: int
    errors: list[ErrorOut]


class CommandOut(_FromCore):
    command: str
    done: int
    refused: int
    failed: int


@router.get("/errors", dependencies=OPEN)
async def errors(
    context: ContextDep,
    search: Annotated[str, Query(max_length=100)] = "",
    page: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> ErrorsOut:
    total, found = await context.telemetry.errors(search=search, page=page)
    return ErrorsOut(
        total=total,
        page_size=context.telemetry.PAGE,
        errors=[ErrorOut.model_validate(error) for error in found],
    )


@router.get("/commands", dependencies=OPEN)
async def commands(context: ContextDep, days: Literal["1", "7", "30", "365"]) -> list[CommandOut]:
    return [CommandOut.model_validate(c) for c in await context.telemetry.commands(int(days))]


class ImageJobsOut(_FromCore):
    waiting: int
    running: int
    done: int
    failed: dict[str, int]
    seconds: float | None


class CleanupOut(BaseModel):
    at: float  # Unix time
    guilds: int
    users: int
    image_jobs: int
    stuck_jobs: int


class JobsOut(BaseModel):
    images: ImageJobsOut
    cleanup: CleanupOut | None
    alerts: bool


@router.get("/jobs", dependencies=OPEN)
async def jobs(context: ContextDep) -> JobsOut:
    images, cleanup = await asyncio.gather(
        context.operations.image_jobs(), context.chores.last_cleanup()
    )
    return JobsOut(
        images=ImageJobsOut.model_validate(images),
        cleanup=CleanupOut(at=cleanup.at, **asdict(cleanup.report)) if cleanup else None,
        alerts=context.alerts.enabled,
    )


@router.post("/alerts/test", status_code=204, dependencies=OPEN)
async def test_alerts(context: ContextDep) -> None:
    if not context.alerts.enabled:
        raise HTTPException(409, "alerts_off")
    try:
        await context.alerts.test()
    except AlertError:
        raise HTTPException(502, "alert_not_sent") from None
