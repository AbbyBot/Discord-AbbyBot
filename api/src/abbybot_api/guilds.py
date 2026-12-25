"""The logged-in user, their servers and each server's configuration."""

from typing import Any
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from abbybot_api.deps import Context, ContextDep, GuildDep, LoginDep, configurable_guilds
from abbybot_api.permissions import (
    INVITE_PERMISSIONS,
    MANAGE_ROLES,
    POST_EMBEDS,
    VIEW_AUDIT_LOG,
    channel_permissions,
    guild_permissions,
)
from abbybot_api.profiles import BotOut, ProfileOut, bot_from_member, profile_from_user
from abbybot_core.guild_config import (
    MAX_AUTOROLES,
    MAX_MESSAGE_LENGTH,
    AutoroleConfig,
    GoodbyeConfig,
    GuildConfig,
    LogCategory,
    LogConfig,
    LogEvent,
    WelcomeConfig,
    events_of,
)
from abbybot_core.i18n import Locale, messages
from abbybot_core.services import GuildSettings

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


class MetaOut(BaseModel):
    invite_url: str
    locales: dict[str, str]
    log_categories: list[LogCategoryOut]
    default_messages: dict[str, dict[str, str]]
    max_message_length: int
    max_autoroles: int


class SettingsPatch(BaseModel):
    """Only the modules being saved. ``None`` means "leave it as it is"."""

    model_config = ConfigDict(extra="forbid")

    locale: Locale | None = None
    events_enabled: bool | None = None
    welcome: WelcomeConfig | None = None
    goodbye: GoodbyeConfig | None = None
    autorole: AutoroleConfig | None = None
    log_moderation: LogConfig | None = None
    log_members: LogConfig | None = None
    log_messages: LogConfig | None = None
    log_server: LogConfig | None = None
    log_voice: LogConfig | None = None

    def modules(self) -> dict[str, BaseModel]:
        values = {name: getattr(self, name) for name in GuildConfig.model_fields}
        return {name: value for name, value in values.items() if value is not None}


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
                kind: messages(locale)[f"greetings.{kind}"] for kind in ("welcome", "goodbye", "dm")
            }
            for locale in Locale
        },
        max_message_length=MAX_MESSAGE_LENGTH,
        max_autoroles=MAX_AUTOROLES,
    )


@router.get("/me")
async def me(context: ContextDep, login: LoginDep) -> ProfileOut:
    cached = await context.sessions.get_profile(login.id)
    if cached is not None:
        return ProfileOut(**cached)
    profile = profile_from_user(await context.discord.current_user(login.session.access_token))
    await context.sessions.set_profile(login.id, profile.model_dump())
    return profile


@router.get("/guilds")
async def list_guilds(context: ContextDep, login: LoginDep) -> list[GuildOut]:
    guilds = await configurable_guilds(context, login)
    active = await context.guilds.active_ids(int(g["id"]) for g in guilds)
    result = [GuildOut(**g, has_bot=int(g["id"]) in active) for g in guilds]
    return sorted(result, key=lambda g: (not g.has_bot, g.name.casefold()))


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
    context: Context, guild_id: int
) -> tuple[list[ChannelOut], list[RoleOut], list[str], BotOut]:
    """Channels, roles, missing permissions and AbbyBot herself, seen as AbbyBot."""
    channels = await context.discord.guild_channels(guild_id)
    roles = await context.discord.guild_roles(guild_id)
    bot = await context.discord.bot_member(guild_id)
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
    needed = {"view_audit_log": VIEW_AUDIT_LOG, "manage_roles": MANAGE_ROLES}
    missing = [name for name, bit in needed.items() if not base & bit]
    return channels_out, roles_out, missing, bot_from_member(bot)


@router.get("/guilds/{guild_id}")
async def guild_detail(context: ContextDep, guild: GuildDep, guild_id: int) -> GuildDetail:
    settings = await _active_settings(context, guild_id)
    channels, roles, missing, bot = await _discord_side(context, guild_id)
    return GuildDetail(
        guild=GuildOut(**guild, has_bot=True),
        bot=bot,
        settings=SettingsOut.of(settings),
        channels=channels,
        roles=roles,
        missing_permissions=missing,
    )


@router.patch("/guilds/{guild_id}/settings")
async def update_settings(
    context: ContextDep, guild: GuildDep, guild_id: int, patch: SettingsPatch
) -> SettingsOut:
    current = await _active_settings(context, guild_id)
    modules = patch.modules()
    if modules:
        await _check_targets(context, guild_id, modules)
    if not modules and patch.locale is None and patch.events_enabled is None:
        return SettingsOut.of(current)
    return SettingsOut.of(
        await context.guilds.update(
            guild_id, locale=patch.locale, events_enabled=patch.events_enabled, modules=modules
        )
    )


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
