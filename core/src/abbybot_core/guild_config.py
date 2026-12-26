"""Per-guild configuration of the event modules, stored as JSON in ``guilds.settings``.

The dashboard writes it and the bot reads it. Every module is a top-level key, so two modules can
be saved at the same time without overwriting each other. Missing keys mean "default", which is
why adding a module or an option does not need a migration.
"""

import logging
import re
from enum import StrEnum
from functools import cache
from typing import Annotated, Any, Literal, Self
from zoneinfo import available_timezones

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    ValidationError,
    field_validator,
    model_validator,
)

log = logging.getLogger(__name__)

MAX_MESSAGE_LENGTH = 1500
MAX_AUTOROLES = 10
MAX_IGNORED_CHANNELS = 50

# IDs travel as strings in JSON: JavaScript cannot represent 64-bit integers exactly.
DiscordId = Annotated[
    int, Field(gt=0, lt=2**63), PlainSerializer(str, return_type=str, when_used="json")
]
Message = Annotated[str, Field(max_length=MAX_MESSAGE_LENGTH)]


class LogCategory(StrEnum):
    MODERATION = "moderation"
    MEMBERS = "members"
    MESSAGES = "messages"
    SERVER = "server"
    VOICE = "voice"


class LogEvent(StrEnum):
    """What can be logged, as ``<category>.<event>``."""

    BAN = "moderation.ban"
    UNBAN = "moderation.unban"
    KICK = "moderation.kick"
    TIMEOUT = "moderation.timeout"
    WARN = "moderation.warn"
    MEMBER_JOIN = "members.join"
    MEMBER_LEAVE = "members.leave"
    MEMBER_NICKNAME = "members.nickname"
    MEMBER_ROLES = "members.roles"
    MEMBER_BOOST = "members.boost"
    MESSAGE_EDIT = "messages.edit"
    MESSAGE_DELETE = "messages.delete"
    MESSAGE_BULK_DELETE = "messages.bulk_delete"
    SERVER_CHANNELS = "server.channels"
    SERVER_ROLES = "server.roles"
    SERVER_EMOJIS = "server.emojis"
    SERVER_INVITES = "server.invites"
    SERVER_SETTINGS = "server.settings"
    VOICE_JOIN = "voice.join"
    VOICE_LEAVE = "voice.leave"
    VOICE_MOVE = "voice.move"

    @property
    def category(self) -> LogCategory:
        return LogCategory(self.value.split(".")[0])


def events_of(category: LogCategory) -> list[LogEvent]:
    return [event for event in LogEvent if event.category is category]


class _Module(BaseModel):
    model_config = ConfigDict(extra="ignore")


class _ChannelModule(_Module):
    enabled: bool = False
    channel_id: DiscordId | None = None

    @model_validator(mode="after")
    def _enabled_needs_a_channel(self) -> Self:
        if self.enabled and self.channel_id is None:
            raise ValueError("channel_required")
        return self


class GoodbyeConfig(_ChannelModule):
    # ``None`` means AbbyBot's default message, in the guild's language.
    message: Message | None = None
    embed: bool = True

    @field_validator("message")
    @classmethod
    def _blank_is_default(cls, value: str | None) -> str | None:
        return value if value and value.strip() else None


class WelcomeConfig(GoodbyeConfig):
    # The direct message is independent of the channel message.
    dm_enabled: bool = False
    dm_message: Message | None = None

    @field_validator("dm_message")
    @classmethod
    def _blank_dm_is_default(cls, value: str | None) -> str | None:
        return value if value and value.strip() else None


@cache
def timezones() -> frozenset[str]:
    return frozenset(available_timezones())


class BirthdayConfig(GoodbyeConfig):
    # When the message is sent: at this hour, on the clock of this place.
    timezone: str = "UTC"
    hour: Annotated[int, Field(ge=0, le=23)] = 9

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, value: str) -> str:
        if value not in timezones():
            raise ValueError("unknown_timezone")
        return value


class AutoroleConfig(_Module):
    enabled: bool = False
    role_ids: list[DiscordId] = Field(default_factory=list, max_length=MAX_AUTOROLES)

    @model_validator(mode="after")
    def _enabled_needs_roles(self) -> Self:
        if self.enabled and not self.role_ids:
            raise ValueError("roles_required")
        return self


class LogConfig(_ChannelModule):
    # ``None`` means every event of the category, including ones added in the future.
    events: list[LogEvent] | None = None
    # Channels (or whole categories) left out. Only used by message and voice logs.
    ignored_channel_ids: list[DiscordId] = Field(
        default_factory=list, max_length=MAX_IGNORED_CHANNELS
    )

    def wants(self, event: LogEvent) -> bool:
        return self.enabled and (self.events is None or event in self.events)


class Penalty(StrEnum):
    """What happens to a member with too many warnings, from mildest to harshest."""

    TIMEOUT = "timeout"
    KICK = "kick"
    BAN = "ban"


WarningCount = Annotated[int, Field(ge=1, le=20)]


class ModerationConfig(_Module):
    enabled: bool = True
    notify: bool = True  # tell members privately what was done, and why
    require_reason: bool = False
    # From how many warnings on each penalty applies. ``None``: never.
    timeout_at: WarningCount | None = None
    kick_at: WarningCount | None = None
    ban_at: WarningCount | None = None
    timeout_minutes: Literal[10, 60, 1440, 10080] = 60

    def penalty(self, warnings: int) -> Penalty | None:
        """The harshest one that applies."""
        for penalty in reversed(Penalty):
            limit: int | None = getattr(self, f"{penalty.value}_at")
            if limit is not None and warnings >= limit:
                return penalty
        return None


class GuildConfig(BaseModel):
    model_config = ConfigDict(extra="ignore")

    welcome: WelcomeConfig = Field(default_factory=WelcomeConfig)
    goodbye: GoodbyeConfig = Field(default_factory=GoodbyeConfig)
    autorole: AutoroleConfig = Field(default_factory=AutoroleConfig)
    birthday: BirthdayConfig = Field(default_factory=BirthdayConfig)
    moderation: ModerationConfig = Field(default_factory=ModerationConfig)
    log_moderation: LogConfig = Field(default_factory=LogConfig)
    log_members: LogConfig = Field(default_factory=LogConfig)
    log_messages: LogConfig = Field(default_factory=LogConfig)
    log_server: LogConfig = Field(default_factory=LogConfig)
    log_voice: LogConfig = Field(default_factory=LogConfig)

    def log(self, category: LogCategory) -> LogConfig:
        config: LogConfig = getattr(self, f"log_{category.value}")
        return config

    @classmethod
    def parse(cls, raw: dict[str, Any]) -> "GuildConfig":
        """Read stored settings. A module that no longer validates falls back to its default."""
        modules: dict[str, Any] = {}
        for name, field in cls.model_fields.items():
            if name not in raw:
                continue
            module: Any = field.annotation
            try:
                modules[name] = module.model_validate(raw[name])
            except ValidationError:
                log.exception("Stored guild settings for %r are invalid: using defaults", name)
        return cls(**modules)


# Placeholders admins can use in welcome and goodbye messages.
MESSAGE_PLACEHOLDERS = ("user_mention", "user_name", "server", "member_count")
_PLACEHOLDER = re.compile(r"\{(" + "|".join(MESSAGE_PLACEHOLDERS) + r")\}")


def render_message(
    template: str, *, user_mention: str, user_name: str, server: str, member_count: int
) -> str:
    """Fill in an admin-written template. Unknown ``{things}`` are left as they are.

    Not ``str.format``: the template is user input and could reach into object attributes.
    """
    values = {
        "user_mention": user_mention,
        "user_name": user_name,
        "server": server,
        "member_count": str(member_count),
    }
    return _PLACEHOLDER.sub(lambda match: values[match[1]], template)
