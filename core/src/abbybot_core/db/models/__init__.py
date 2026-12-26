"""All ORM models. Importing this package registers every table on ``Base.metadata``."""

from abbybot_core.db.models.activity import MentionCounter
from abbybot_core.db.models.admins import Admin
from abbybot_core.db.models.content import EventMessage, EventMessageType
from abbybot_core.db.models.guilds import Guild, Language, Member
from abbybot_core.db.models.history import SettingsChange
from abbybot_core.db.models.jobs import ImageJob, JobStatus
from abbybot_core.db.models.moderation import MemberWarning
from abbybot_core.db.models.oversight import AdminAction, BlockedGuild
from abbybot_core.db.models.telemetry import CommandUsage, ErrorGroup, ErrorGuild
from abbybot_core.db.models.users import User

__all__ = [
    "Admin",
    "AdminAction",
    "BlockedGuild",
    "CommandUsage",
    "ErrorGroup",
    "ErrorGuild",
    "EventMessage",
    "EventMessageType",
    "Guild",
    "ImageJob",
    "JobStatus",
    "Language",
    "Member",
    "MemberWarning",
    "MentionCounter",
    "SettingsChange",
    "User",
]
