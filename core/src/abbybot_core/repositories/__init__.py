"""Persistence layer: the only code that builds queries. Each repository wraps one session."""

from abbybot_core.repositories.content import ContentRepository
from abbybot_core.repositories.guilds import GuildInfo, GuildRepository
from abbybot_core.repositories.history import HistoryRepository
from abbybot_core.repositories.members import MemberInfo, MemberRepository
from abbybot_core.repositories.mentions import MentionCounterRepository
from abbybot_core.repositories.users import UserInfo, UserRepository

__all__ = [
    "ContentRepository",
    "GuildInfo",
    "GuildRepository",
    "HistoryRepository",
    "MemberInfo",
    "MemberRepository",
    "MentionCounterRepository",
    "UserInfo",
    "UserRepository",
]
