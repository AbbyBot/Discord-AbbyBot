"""The logged-in user, their servers and each server's configuration."""

from datetime import datetime
from typing import Annotated, Any
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Path
from pydantic import BaseModel, ConfigDict, Field

from abbybot_api.deps import (
    Context,
    ContextDep,
    GuildDep,
    Login,
    LoginDep,
    configurable_guilds,
    find_guild,
)
from abbybot_api.directory import SYNC_COOLDOWN
from abbybot_api.permissions import (
    INVITE_PERMISSIONS,
    NEEDED,
    POST_EMBEDS,
    channel_permissions,
    guild_permissions,
)
from abbybot_api.profiles import BotOut, ProfileOut, bot_from_member
from abbybot_core.deliveries import Delivery, DeliveryProblem
from abbybot_core.departures import MAX_REASON_LENGTH, Departure
from abbybot_core.guild_config import (
    MAX_AUTOROLES,
    MAX_MESSAGE_LENGTH,
    AutoroleConfig,
    BirthdayConfig,
    GoodbyeConfig,
    GuildConfig,
    LogCategory,
    LogConfig,
    LogEvent,
    ModerationConfig,
    WelcomeConfig,
    events_of,
)
from abbybot_core.i18n import Locale, messages
from abbybot_core.samples import SampleKind
from abbybot_core.services import Actor, GuildSettings

router = APIRouter(prefix="/api", tags=["dashboard"])

TEXT_CHANNEL, VOICE_CHANNEL, CATEGORY, ANNOUNCEMENTS, STAGE, FORUM = 0, 2, 4, 5, 13, 15
POSTABLE = {TEXT_CHANNEL, ANNOUNCEMENTS}
LISTED = {TEXT_CHANNEL, VOICE_CHANNEL, CATEGORY, ANNOUNCEMENTS, STAGE, FORUM}


class GuildOut(BaseModel):
    id: str
    name: str
    icon: str | None
    banner: str | None = None
    members: int | None = None
    online: int | None = None
    has_bot: bool


class ChannelOut(BaseModel):
    id: str
    name: str
    type: int
    parent_id: str | None
    position: int
    postable: bool  # a place for messages (not a category or a voice channel)
    writable: bool  # ...where AbbyBot has permission to post


class RoleOut(BaseModel):
    id: str
    name: str
    # One colour, two for a gradient or three for a holographic role. Empty: no colour.
    colors: list[int]
    icon: str | None
    emoji: str | None
    position: int
    assignable: bool


class LogCategoryOut(BaseModel):
    id: LogCategory
    events: list[LogEvent]


class SettingsOut(BaseModel):
    locale: Locale
    events_enabled: bool
    modules: GuildConfig

    @classmethod
    def of(cls, settings: GuildSettings) -> "SettingsOut":
        return cls(
            locale=settings.locale,
            events_enabled=settings.events_enabled,
            modules=settings.config,
        )


class GuildDetail(BaseModel):
    guild: GuildOut
    bot: BotOut
    settings: SettingsOut
    channels: list[ChannelOut]
    roles: list[RoleOut]
    missing_permissions: list[str]
    problems: list[DeliveryProblem]  # messages or roles that could not be delivered


class MetaOut(BaseModel):
    invite_url: str
    locales: dict[str, str]
    log_categories: list[LogCategoryOut]
    default_messages: dict[str, dict[str, str]]
    max_message_length: int
    max_autoroles: int
    max_reason_length: int
    sync_cooldown: int  # seconds


class StatusOut(BaseModel):
    online: bool
    latency_ms: int | None


class AccountOut(BaseModel):
    user: ProfileOut
    guilds: list[GuildOut]


class SettingsPatch(BaseModel):
    """Only the modules being saved. ``None`` means "leave it as it is"."""

    model_config = ConfigDict(extra="forbid")

    locale: Locale | None = None
    events_enabled: bool | None = None
    welcome: WelcomeConfig | None = None
    goodbye: GoodbyeConfig | None = None
    birthday: BirthdayConfig | None = None
    autorole: AutoroleConfig | None = None
    moderation: ModerationConfig | None = None
    log_moderation: LogConfig | None = None
    log_members: LogConfig | None = None
    log_messages: LogConfig | None = None
    log_server: LogConfig | None = None
    log_voice: LogConfig | None = None

    def modules(self) -> dict[str, BaseModel]:
        values = {name: getattr(self, name) for name in GuildConfig.model_fields}
        return {name: value for name, value in values.items() if value is not None}


class TestIn(BaseModel):
    """A module as it is in the editor, saved or not."""

    model_config = ConfigDict(extra="forbid")

    kind: SampleKind
    locale: Locale
    settings: SettingsPatch


class WarningOut(BaseModel):
    id: str
    user_id: str
    user_name: str
    moderator_name: str | None
    reason: str | None
    at: datetime


class LeaveIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reason: str | None = Field(None, max_length=MAX_REASON_LENGTH)


class LeaveOut(BaseModel):
    announced: bool  # whether AbbyBot found a channel to say it


class HistoryOut(BaseModel):
    id: int
    user_name: str | None
    module: str
    changes: dict[str, tuple[Any, Any]]
    at: datetime


@router.get("/meta")
async def meta(context: ContextDep) -> MetaOut:
    """Static data for the UI. Public."""
    query = urlencode(
        {
            "client_id": context.settings.discord_client_id,
            "scope": "bot applications.commands",
            "permissions": INVITE_PERMISSIONS,
        }
    )
    return MetaOut(
        invite_url=f"{context.settings.discord_authorize_url}?{query}",
        locales={locale.value: locale.native_name for locale in Locale},
        log_categories=[LogCategoryOut(id=c, events=events_of(c)) for c in LogCategory],
        default_messages={
            locale.value: {
                kind: messages(locale)[f"greetings.{kind}"]
                for kind in ("welcome", "goodbye", "dm", "birthday")
            }
            for locale in Locale
        },
        max_message_length=MAX_MESSAGE_LENGTH,
        max_autoroles=MAX_AUTOROLES,
        max_reason_length=MAX_REASON_LENGTH,
        sync_cooldown=SYNC_COOLDOWN,
    )


@router.get("/status")
async def bot_status(context: ContextDep, login: LoginDep) -> StatusOut:
    """Whether AbbyBot is connected to Discord."""
    status = await context.status.read()
    if status is None:
        return StatusOut(online=False, latency_ms=None)
    return StatusOut(online=True, latency_ms=status.latency_ms)


@router.get("/me")
async def me(context: ContextDep, login: LoginDep) -> ProfileOut:
    return await context.directory.profile(login.id, login.session.access_token)


async def _guilds_out(context: Context, guilds: list[dict[str, Any]]) -> list[GuildOut]:
    active = await context.guilds.active_ids(int(g["id"]) for g in guilds)
    result = [GuildOut(**g, has_bot=int(g["id"]) in active) for g in guilds]
    return sorted(result, key=lambda g: (not g.has_bot, g.name.casefold()))


@router.get("/guilds")
async def list_guilds(context: ContextDep, login: LoginDep) -> list[GuildOut]:
    return await _guilds_out(context, await configurable_guilds(context, login))


async def _claim_sync(context: Context, login: Login) -> None:
    wait = await context.directory.claim_sync(login.session.user_id)
    if wait:
        raise HTTPException(429, "sync_cooldown", {"Retry-After": str(wait)})


@router.post("/sync")
async def sync_account(context: ContextDep, login: LoginDep) -> AccountOut:
    """Ask Discord again for the user's profile and servers."""
    await _claim_sync(context, login)
    user = await context.directory.profile(login.id, login.session.access_token, refresh=True)
    guilds = await configurable_guilds(context, login, refresh=True)
    return AccountOut(user=user, guilds=await _guilds_out(context, guilds))


async def _active_settings(context: Context, guild_id: int) -> GuildSettings:
    settings = await context.guilds.get_settings(guild_id)
    if settings is None:
        raise HTTPException(404, "bot_not_in_guild")
    return settings


def _role_colors(role: dict[str, Any]) -> list[int]:
    colors = role.get("colors") or {"primary_color": role.get("color", 0)}
    names = ("primary_color", "secondary_color", "tertiary_color")
    return [colors[name] for name in names if colors.get(name)]


async def _discord_side(
    context: Context, guild_id: int, *, refresh: bool = False
) -> tuple[list[ChannelOut], list[RoleOut], list[str], BotOut]:
    """Channels, roles, missing permissions and AbbyBot herself, seen as AbbyBot."""
    guild = await context.directory.guild(guild_id, refresh=refresh)
    channels, roles, bot = guild["channels"], guild["roles"], guild["bot"]
    bot_id, bot_roles = bot["user"]["id"], bot["roles"]

    base = guild_permissions(guild_id, bot_roles, roles)
    top = max((r["position"] for r in roles if r["id"] in bot_roles), default=0)

    def writable(channel: dict[str, Any]) -> bool:
        allowed = channel_permissions(base, guild_id, bot_id, bot_roles, channel)
        return allowed & POST_EMBEDS == POST_EMBEDS

    channels_out = [
        ChannelOut(
            id=c["id"],
            name=c["name"],
            type=c["type"],
            parent_id=c.get("parent_id"),
            position=c.get("position", 0),
            postable=c["type"] in POSTABLE,
            writable=c["type"] in POSTABLE and writable(c),
        )
        for c in channels
        if c["type"] in LISTED
    ]
    roles_out = [
        RoleOut(
            id=r["id"],
            name=r["name"],
            colors=_role_colors(r),
            icon=r.get("icon"),
            emoji=r.get("unicode_emoji"),
            position=r["position"],
            assignable=not r["managed"] and r["position"] < top,
        )
        for r in sorted(roles, key=lambda r: -r["position"])
        if int(r["id"]) != guild_id  # @everyone
    ]
    missing = [name for name, bit in NEEDED.items() if not base & bit]
    return channels_out, roles_out, missing, bot_from_member(bot)


async def _detail(context: Context, guild: dict[str, Any], *, refresh: bool = False) -> GuildDetail:
    guild_id = int(guild["id"])
    settings = await _active_settings(context, guild_id)
    channels, roles, missing, bot = await _discord_side(context, guild_id, refresh=refresh)
    return GuildDetail(
        guild=GuildOut(**guild, has_bot=True),
        bot=bot,
        settings=SettingsOut.of(settings),
        channels=channels,
        roles=roles,
        missing_permissions=missing,
        problems=await context.deliveries.problems(guild_id),
    )


@router.get("/guilds/{guild_id}")
async def guild_detail(context: ContextDep, guild: GuildDep) -> GuildDetail:
    return await _detail(context, guild)


@router.post("/guilds/{guild_id}/sync")
async def sync_guild(
    context: ContextDep, login: LoginDep, guild: GuildDep, guild_id: int
) -> GuildDetail:
    """Ask Discord again for one server: member counts, channels, roles and permissions."""
    await _claim_sync(context, login)
    guilds = await configurable_guilds(context, login, refresh=True)
    return await _detail(context, find_guild(guilds, guild_id), refresh=True)


@router.patch("/guilds/{guild_id}/settings")
async def update_settings(
    context: ContextDep, login: LoginDep, guild: GuildDep, guild_id: int, patch: SettingsPatch
) -> SettingsOut:
    current = await _active_settings(context, guild_id)
    modules = patch.modules()
    if modules:
        await _check_targets(context, guild_id, modules)
    if not modules and patch.locale is None and patch.events_enabled is None:
        return SettingsOut.of(current)
    updated = await context.guilds.update(
        guild_id,
        locale=patch.locale,
        events_enabled=patch.events_enabled,
        modules=modules,
        actor=Actor(int(login.session.user_id), login.session.username),
    )
    await context.deliveries.clear(guild_id, modules)  # they may be fixed now
    return SettingsOut.of(updated)


@router.get("/guilds/{guild_id}/history")
async def guild_history(context: ContextDep, guild: GuildDep, guild_id: int) -> list[HistoryOut]:
    return [
        HistoryOut(id=e.id, user_name=e.user_name, module=e.module, changes=e.changes, at=e.at)
        for e in await context.guilds.history(guild_id)
    ]


@router.get("/guilds/{guild_id}/warnings")
async def list_warnings(context: ContextDep, guild: GuildDep, guild_id: int) -> list[WarningOut]:
    """The latest warnings of every member."""
    return [
        WarningOut(
            id=str(w.id),
            user_id=str(w.user_id),
            user_name=w.user_name,
            moderator_name=w.moderator_name,
            reason=w.reason,
            at=w.at,
        )
        for w in await context.warnings.latest(guild_id)
    ]


@router.delete("/guilds/{guild_id}/warnings/{warning_id}", status_code=204)
async def remove_warning(
    context: ContextDep,
    guild: GuildDep,
    guild_id: int,
    warning_id: Annotated[int, Path(gt=0, lt=2**63)],
) -> None:
    """Also fine if someone else removed it before."""
    await context.warnings.remove(guild_id, warning_id)


@router.post("/guilds/{guild_id}/test", status_code=204)
async def send_test(
    context: ContextDep, login: LoginDep, guild: GuildDep, guild_id: int, test: TestIn
) -> None:
    """Have AbbyBot send a message as if the event had just happened to the user."""
    await _active_settings(context, guild_id)
    module = getattr(test.settings, test.kind.module)
    dm = test.kind is SampleKind.WELCOME_DM
    if module is None or not (module.dm_enabled if dm else module.enabled):
        raise HTTPException(422, "invalid_data")
    await _check_targets(context, guild_id, {test.kind.module: module})
    wait = await context.directory.claim_test(login.session.user_id)
    if wait:
        raise HTTPException(429, "test_cooldown", {"Retry-After": str(wait)})
    result = await context.samples.send(
        guild_id, int(login.session.user_id), test.kind, test.locale, module
    )
    if result is not Delivery.SENT:
        raise HTTPException(409, f"test_{'dm_closed' if dm else result.value}")


@router.post("/guilds/{guild_id}/leave")
async def leave_guild(
    context: ContextDep, login: LoginDep, guild: GuildDep, guild_id: int, body: LeaveIn
) -> LeaveOut:
    """Have AbbyBot say who removes her, and why, and leave the server."""
    # Not something for a former administrator, so the copy of their servers is not enough.
    find_guild(await configurable_guilds(context, login, refresh=True), guild_id)
    await _active_settings(context, guild_id)
    result = await context.departures.leave(
        guild_id, int(login.session.user_id), login.session.username, body.reason or None
    )
    if result is Departure.FAILED:
        raise HTTPException(409, "leave_failed")
    await context.directory.forget_guild(guild_id)
    return LeaveOut(announced=result is Departure.LEFT)


async def _check_targets(context: Context, guild_id: int, modules: dict[str, BaseModel]) -> None:
    """Enabled modules must point to this guild's own channels and to roles AbbyBot can give.

    Without this, someone could make AbbyBot post into a server they do not administer.
    """
    channels, roles, *_ = await _discord_side(context, guild_id)
    postable = {int(c.id) for c in channels if c.postable}
    assignable = {int(r.id) for r in roles if r.assignable}
    for name, module in modules.items():
        if isinstance(module, AutoroleConfig):
            if module.enabled and not set(module.role_ids) <= assignable:
                raise HTTPException(422, "role_not_assignable")
        elif isinstance(module, GoodbyeConfig | LogConfig):
            if module.enabled and module.channel_id not in postable:
                raise HTTPException(422, "unknown_channel")
            if isinstance(module, LogConfig) and module.events is not None:
                category = LogCategory(name.removeprefix("log_"))
                if not set(module.events) <= set(events_of(category)):
                    raise HTTPException(422, "unknown_event")
