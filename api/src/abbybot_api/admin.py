"""The internal panel, for the people who run AbbyBot.

It reads, except for removing AbbyBot from servers: that always leaves a trace in the history.

Two steps: sign in with Discord as someone on the list (``abbybot-admin``), then their password.
For everyone else none of this exists: 404.
"""

import asyncio
import logging
from dataclasses import asdict
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from abbybot_api import __version__
from abbybot_api.alerts import AlertError
from abbybot_api.deps import Context, ContextDep, Login, LoginDep
from abbybot_core.deliveries import Delivery
from abbybot_core.departures import MAX_REASON_LENGTH, Departure
from abbybot_core.requests import BotOfflineError
from abbybot_core.services import Action, ActionOutcome, AdminAccount, ServerSummary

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
    blocked: bool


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


async def _server(context: Context, server: ServerSummary, blocked: bool) -> ServerOut:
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
        blocked=blocked,
    )


@router.get("/servers", dependencies=OPEN)
async def servers(
    context: ContextDep,
    search: Annotated[str, Query(max_length=100)] = "",
    left: bool = False,
    page: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> ServersOut:
    total, found = await context.operations.servers(search=search, left=left, page=page)
    blocked = await context.oversight.blocked_among([server.id for server in found])
    return ServersOut(
        total=total,
        page_size=context.operations.PAGE,
        servers=await asyncio.gather(*(_server(context, s, s.id in blocked) for s in found)),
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


# --- acting on servers ---------------------------------------------------------------------------


GuildId = Annotated[int, Path(ge=1, lt=2**63)]


class RemovalIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    block: bool
    # For the history of the panel. The server only gets ``message``.
    reason: Annotated[str, Field(min_length=1, max_length=500)]
    announce: bool = True
    message: Annotated[str, Field(max_length=MAX_REASON_LENGTH)] = ""


class RemovalOut(BaseModel):
    left: bool  # false: blocked, but the bot could not be asked and will leave later
    announced: bool


@router.post("/servers/{guild_id}/removal", dependencies=OPEN)
async def remove_from_server(
    context: ContextDep, login: LoginDep, guild_id: GuildId, body: RemovalIn
) -> RemovalOut:
    server = await context.operations.server(guild_id)
    if server is None:
        raise HTTPException(404, "not_found")
    inside = server.left_at is None
    if not inside and not body.block:
        raise HTTPException(409, "not_there")

    action = Action.BLOCK if body.block else Action.REMOVE
    admin_id = int(login.session.user_id)
    action_id = await context.oversight.begin(
        action,
        admin_id=admin_id,
        admin_name=login.session.username,
        guild_id=guild_id,
        guild_name=server.name,
        reason=body.reason,
    )
    log.warning("Internal panel: %s asked to %s guild %s", admin_id, action, guild_id)
    if not inside:
        await context.oversight.finish(action_id, ActionOutcome.DONE)
        return RemovalOut(left=True, announced=False)

    offline = False
    try:
        result = await context.departures.expel(
            guild_id, admin_id, announce=body.announce, message=body.message or None
        )
    except BotOfflineError:
        offline, result = True, Departure.FAILED
    if result is not Departure.FAILED:
        await context.oversight.finish(action_id, ActionOutcome.DONE)
        await context.directory.forget_guild(guild_id)
        return RemovalOut(left=True, announced=result is Departure.LEFT)
    if body.block:  # the bot looks for blocked servers when it starts and from time to time
        await context.oversight.finish(action_id, ActionOutcome.PENDING)
        return RemovalOut(left=False, announced=False)
    await context.oversight.finish(action_id, ActionOutcome.FAILED)
    if offline:
        raise BotOfflineError
    raise HTTPException(409, "leave_failed")


class BlockedServerOut(_FromCore):
    id: Annotated[str, Field(coerce_numbers_to_str=True)]
    name: str
    reason: str
    blocked_at: datetime


@router.get("/blocks", dependencies=OPEN)
async def blocks(context: ContextDep) -> list[BlockedServerOut]:
    return [BlockedServerOut.model_validate(server) for server in await context.oversight.blocked()]


@router.delete("/blocks/{guild_id}", status_code=204, dependencies=OPEN)
async def unblock(context: ContextDep, login: LoginDep, guild_id: GuildId) -> None:
    admin_id = int(login.session.user_id)
    if not await context.oversight.unblock(
        guild_id, admin_id=admin_id, admin_name=login.session.username
    ):
        raise HTTPException(404, "not_blocked")
    log.warning("Internal panel: %s unblocked guild %s", admin_id, guild_id)


class ActionOut(_FromCore):
    id: Annotated[str, Field(coerce_numbers_to_str=True)]
    admin_id: Annotated[str, Field(coerce_numbers_to_str=True)]
    admin_name: str
    action: str
    outcome: str
    server_id: Annotated[str, Field(coerce_numbers_to_str=True)]
    server_name: str
    reason: str | None
    at: datetime


class HistoryOut(BaseModel):
    total: int
    page_size: int
    actions: list[ActionOut]


@router.get("/history", dependencies=OPEN)
async def history(
    context: ContextDep, page: Annotated[int, Query(ge=0, le=10_000)] = 0
) -> HistoryOut:
    total, found = await context.oversight.history(page)
    return HistoryOut(
        total=total,
        page_size=context.oversight.PAGE,
        actions=[ActionOut.model_validate(entry) for entry in found],
    )
