"""Login with Discord (OAuth2 authorization code flow)."""

import logging
import secrets
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Cookie, Response
from fastapi.responses import RedirectResponse

from abbybot_api.deps import SESSION_COOKIE, ContextDep, LoginDep
from abbybot_api.discord import OAUTH_SCOPES, DiscordError
from abbybot_api.sessions import MAX_SESSION_SECONDS, Session

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["auth"])

STATE_COOKIE = "abbybot_oauth_state"
STATE_PATH = "/api/auth"
# At the end of the state, for logins that started in the internal panel. Tokens have no dots.
TO_ADMIN = ".admin"


@router.get("/login")
async def login(context: ContextDep, admin: bool = False) -> RedirectResponse:
    settings = context.settings
    state = secrets.token_urlsafe(32) + (TO_ADMIN if admin else "")
    query = urlencode(
        {
            "client_id": settings.discord_client_id,
            "response_type": "code",
            "redirect_uri": settings.redirect_uri,
            "scope": OAUTH_SCOPES,
            "state": state,
            "prompt": "none",  # skip the consent screen when it was already accepted
        }
    )
    response = RedirectResponse(f"{settings.discord_authorize_url}?{query}", 302)
    response.set_cookie(
        STATE_COOKIE,
        state,
        max_age=600,
        path=STATE_PATH,
        httponly=True,
        samesite="lax",
        secure=settings.secure_cookies,
    )
    return response


@router.get("/callback")
async def callback(
    context: ContextDep,
    code: str | None = None,
    state: str | None = None,
    abbybot_oauth_state: Annotated[str | None, Cookie()] = None,
) -> RedirectResponse:
    settings = context.settings

    def back_to(path: str) -> RedirectResponse:
        response = RedirectResponse(f"{settings.web_url}{path}", 302)
        response.delete_cookie(STATE_COOKIE, path=STATE_PATH)
        return response

    if code is None:  # the user pressed "Cancel" on Discord
        return back_to("/login?error=login_cancelled")
    # The state ties this callback to the browser that started the login.
    if (
        not state
        or not abbybot_oauth_state
        or not secrets.compare_digest(state.encode(), abbybot_oauth_state.encode())
    ):
        return back_to("/login?error=login_failed")
    try:
        token = await context.discord.exchange_code(code)
        user = await context.discord.current_user(token["access_token"])
    except DiscordError:
        log.warning("Discord login failed", exc_info=True)
        return back_to("/login?error=login_failed")

    ttl = max(1, min(MAX_SESSION_SECONDS, int(token["expires_in"])))
    session_id = await context.sessions.create(
        Session(
            user_id=user["id"],
            username=user.get("global_name") or user["username"],
            avatar=user.get("avatar"),
            access_token=token["access_token"],
        ),
        ttl,
    )
    response = back_to("/admin" if state.endswith(TO_ADMIN) else "/servers")
    response.set_cookie(
        SESSION_COOKIE,
        session_id,
        max_age=ttl,
        httponly=True,
        samesite="lax",
        secure=settings.secure_cookies,
    )
    return response


@router.post("/logout", status_code=204)
async def logout(context: ContextDep, login: LoginDep) -> Response:
    await context.end_session(login.id)
    try:
        await context.discord.revoke_token(login.session.access_token)
    except DiscordError:
        log.info("Could not revoke a Discord token on logout", exc_info=True)
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE)
    return response
