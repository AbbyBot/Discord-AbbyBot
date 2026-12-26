"""Business logic. Applications (bot, worker, API) talk to AbbyBot only through these services.

Services take and return plain values and dataclasses (never ORM objects or Discord objects) and
open one database session per operation.
"""

from dataclasses import dataclass

from abbybot_core.cache import Cache
from abbybot_core.db import Database
from abbybot_core.queue import JobQueue
from abbybot_core.services.admins import AdminAccount, AdminService
from abbybot_core.services.birthdays import BirthdayService
from abbybot_core.services.guilds import Actor, GuildService, GuildSettings, HistoryEntry
from abbybot_core.services.images import ImageJobState, ImageService
from abbybot_core.services.maintenance import CleanupReport, MaintenanceService
from abbybot_core.services.members import MemberService, SyncResult
from abbybot_core.services.mentions import MentionReply, MentionService
from abbybot_core.services.operations import (
    ImageJobTotals,
    OperationsService,
    ServerSummary,
    Totals,
)
from abbybot_core.services.oversight import (
    Action,
    ActionEntry,
    ActionOutcome,
    BlockedServer,
    OversightService,
)
from abbybot_core.services.reactions import ReactionService
from abbybot_core.services.telemetry import (
    AffectedServer,
    CommandTotals,
    ErrorNews,
    ErrorSummary,
    Outcome,
    TelemetryService,
)
from abbybot_core.services.users import UserService
from abbybot_core.services.warnings import WarningEntry, WarningService
from abbybot_core.signals import Signals
from abbybot_core.storage import Storage


@dataclass(frozen=True, slots=True)
class Services:
    guilds: GuildService
    members: MemberService
    mentions: MentionService
    users: UserService
    reactions: ReactionService
    warnings: WarningService
    birthdays: BirthdayService
    oversight: OversightService
    # Only when object storage and the job queue are available.
    images: ImageService | None = None

    @classmethod
    def build(
        cls,
        database: Database,
        cache: Cache,
        *,
        storage: Storage | None = None,
        queue: JobQueue | None = None,
        signals: Signals | None = None,
    ) -> "Services":
        images = ImageService(database, storage, queue) if storage and queue else None
        return cls(
            guilds=GuildService(database, cache, signals),
            members=MemberService(database),
            mentions=MentionService(database),
            users=UserService(database, cache, signals),
            reactions=ReactionService(database),
            warnings=WarningService(database),
            birthdays=BirthdayService(database),
            oversight=OversightService(database),
            images=images,
        )


__all__ = [
    "Action",
    "ActionEntry",
    "ActionOutcome",
    "Actor",
    "AdminAccount",
    "AdminService",
    "AffectedServer",
    "BirthdayService",
    "BlockedServer",
    "CleanupReport",
    "CommandTotals",
    "ErrorNews",
    "ErrorSummary",
    "GuildService",
    "GuildSettings",
    "HistoryEntry",
    "ImageJobState",
    "ImageJobTotals",
    "ImageService",
    "MaintenanceService",
    "MemberService",
    "MentionReply",
    "MentionService",
    "OperationsService",
    "Outcome",
    "OversightService",
    "ReactionService",
    "ServerSummary",
    "Services",
    "SyncResult",
    "TelemetryService",
    "Totals",
    "UserService",
    "WarningEntry",
    "WarningService",
]
