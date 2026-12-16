"""Business logic. Applications (bot, worker, API) talk to AbbyBot only through these services.

Services take and return plain values and dataclasses (never ORM objects or Discord objects) and
open one database session per operation.
"""

from dataclasses import dataclass

from abbybot_core.cache import Cache
from abbybot_core.db import Database
from abbybot_core.queue import JobQueue
from abbybot_core.services.dialogues import DialogueService
from abbybot_core.services.guilds import GuildService, GuildSettings
from abbybot_core.services.images import ImageJobState, ImageService
from abbybot_core.services.members import MemberService, SyncResult
from abbybot_core.services.mentions import MentionReply, MentionService
from abbybot_core.services.reactions import ReactionService
from abbybot_core.services.users import UserService
from abbybot_core.storage import Storage


@dataclass(frozen=True, slots=True)
class Services:
    guilds: GuildService
    members: MemberService
    mentions: MentionService
    dialogues: DialogueService
    users: UserService
    reactions: ReactionService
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
    ) -> "Services":
        images = ImageService(database, storage, queue) if storage and queue else None
        return cls(
            guilds=GuildService(database, cache),
            members=MemberService(database),
            mentions=MentionService(database),
            dialogues=DialogueService(database),
            users=UserService(database, cache),
            reactions=ReactionService(database),
            images=images,
        )


__all__ = [
    "DialogueService",
    "GuildService",
    "GuildSettings",
    "ImageJobState",
    "ImageService",
    "MemberService",
    "MentionReply",
    "MentionService",
    "ReactionService",
    "Services",
    "SyncResult",
    "UserService",
]
