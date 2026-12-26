"""Request dependencies: who is asking and what they may touch."""

from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Cookie, Depends, HTTPException, Path, Request

from abbybot_api.alerts import Alerts
from abbybot_api.config import ApiSettings
from abbybot_api.directory import Directory
from abbybot_api.discord import DiscordClient
from abbybot_api.gate import Gate
from abbybot_api.health import Health
from abbybot_api.sessions import Session, SessionStore
from abbybot_core.chores import Chores
from abbybot_core.deliveries import Deliveries
from abbybot_core.departures import Departures
from abbybot_core.samples import SampleSender
from abbybot_core.services import (
    AdminService,
    GuildService,
    OperationsService,
    OversightService,
    TelemetryService,
    UserService,
    WarningService,
)
from abbybot_core.status import StatusBoard

SESSION_COOKIE = "abbybot_session"


@dataclass(slots=True)
class Context:
    """Everything the routes need, built once at startup (``app.state.context``)."""

    settings: ApiSettings
    discord: DiscordClient
    directory: Directory
    sessions: SessionStore
    guilds: GuildService
    deliveries: Deliveries
    samples: SampleSender
    status: StatusBoard
    departures: Departures
    warnings: WarningService
    users: UserService
    # The internal panel
    admins: AdminService
    gate: Gate
    operations: OperationsService
    health: Health
    telemetry: TelemetryService
    chores: Chores
    alerts: Alerts
    oversight: OversightService

    async def end_session(self, session_id: str) -> None:
        await self.sessions.delete(session_id)
        await self.gate.close(session_id)
        await self.directory.forget_session(session_id)


def get_context(request: Request) -> Context:
    context: Context = request.app.state.context
    return context


ContextDep = Annotated[Context, Depends(get_context)]


@dataclass(frozen=True, slots=True)
class Login:
    id: str
    session: Session


async def require_login(
    context: ContextDep,
    abbybot_session: Annotated[str | None, Cookie()] = None,
) -> Login:
    session = await context.sessions.get(abbybot_session) if abbybot_session else None
    if session is None or abbybot_session is None:
        raise HTTPException(401, "login_required")
    return Login(abbybot_session, session)


LoginDep = Annotated[Login, Depends(require_login)]


async def configurable_guilds(
    context: Context, login: Login, *, refresh: bool = False
) -> list[dict[str, Any]]:
    return await context.directory.user_guilds(
        login.id, login.session.access_token, refresh=refresh
    )


def find_guild(guilds: list[dict[str, Any]], guild_id: int) -> dict[str, Any]:
    for guild in guilds:
        if int(guild["id"]) == guild_id:
            return guild
    # Same answer whether it does not exist or belongs to someone else.
    raise HTTPException(404, "guild_not_found")


async def require_guild(
    context: ContextDep, login: LoginDep, guild_id: Annotated[int, Path(gt=0, lt=2**63)]
) -> dict[str, Any]:
    """The guild in the URL, only if the user may configure it. Checked on every request."""
    return find_guild(await configurable_guilds(context, login), guild_id)


GuildDep = Annotated[dict[str, Any], Depends(require_guild)]
