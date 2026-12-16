"""Business logic. Applications (bot, worker, API) talk to AbbyBot only through these services.

Services take and return plain values and dataclasses (never ORM objects or Discord objects) and
open one database session per operation.
"""

from dataclasses import dataclass

from abbybot_core.cache import Cache
from abbybot_core.db import Database
from abbybot_core.services.dialogues import DialogueService
from abbybot_core.services.guilds import GuildService, GuildSettings
from abbybot_core.services.members import MemberService, SyncResult
from abbybot_core.services.mentions import MentionReply, MentionService
from abbybot_core.services.reactions import ReactionService
from abbybot_core.services.users import UserService


@dataclass(frozen=True, slots=True)
class Services:
    guilds: GuildService
    members: MemberService
    mentions: MentionService
    dialogues: DialogueService
    users: UserService
    reactions: ReactionService

    @classmethod
    def build(cls, database: Database, cache: Cache) -> "Services":
        return cls(
            guilds=GuildService(database, cache),
            members=MemberService(database),
            mentions=MentionService(database),
            dialogues=DialogueService(database),
            users=UserService(database, cache),
            reactions=ReactionService(database),
        )


__all__ = [
    "DialogueService",
    "GuildService",
    "GuildSettings",
    "MemberService",
    "MentionReply",
    "MentionService",
    "ReactionService",
    "Services",
    "SyncResult",
    "UserService",
]
