"""Request dependencies: who is asking and what they may touch."""

from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Cookie, Depends, HTTPException, Path, Request

from abbybot_api.config import ApiSettings
from abbybot_api.discord import DiscordClient
from abbybot_api.permissions import can_configure
from abbybot_api.sessions import Session, SessionStore
from abbybot_core.services import GuildService

SESSION_COOKIE = "abbybot_session"


@dataclass(slots=True)
class Context:
    """Everything the routes need, built once at startup (``app.state.context``)."""

    settings: ApiSettings
    discord: DiscordClient
    sessions: SessionStore
    guilds: GuildService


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


async def configurable_guilds(context: Context, login: Login) -> list[dict[str, Any]]:
    """Guilds the user owns or administers, according to Discord (cached for a minute)."""
    guilds = await context.sessions.get_guilds(login.id)
    if guilds is None:
        everything = await context.discord.user_guilds(login.session.access_token)
        guilds = [
            {
                "id": g["id"],
                "name": g["name"],
                "icon": g.get("icon"),
                "banner": g.get("banner"),
                "members": g.get("approximate_member_count"),
                "online": g.get("approximate_presence_count"),
            }
            for g in everything
            if can_configure(g)
        ]
        await context.sessions.set_guilds(login.id, guilds)
    return guilds


async def require_guild(
    context: ContextDep, login: LoginDep, guild_id: Annotated[int, Path(gt=0, lt=2**63)]
) -> dict[str, Any]:
    """The guild in the URL, only if the user may configure it. Checked on every request."""
    for guild in await configurable_guilds(context, login):
        if int(guild["id"]) == guild_id:
            return guild
    # Same answer whether it does not exist or belongs to someone else.
    raise HTTPException(404, "guild_not_found")


GuildDep = Annotated[dict[str, Any], Depends(require_guild)]
