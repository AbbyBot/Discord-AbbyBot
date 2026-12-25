"""AbbyBot's reaction when someone mentions her: the more she is pinged, the grumpier she gets."""

from dataclasses import dataclass
from datetime import timedelta

from abbybot_core.db import Database
from abbybot_core.db.models import EventMessageType
from abbybot_core.i18n import Locale, t
from abbybot_core.repositories import (
    ContentRepository,
    MentionCounterRepository,
    UserInfo,
    UserRepository,
)

# She gets angry from the 4th mention in a row and forgives (starting over) at the 8th.
ANGRY_AFTER = 3
FORGIVE_AFTER = 7
# Mentions further apart than this do not add up.
MENTION_DECAY = timedelta(minutes=10)


def mood_for(count: int) -> EventMessageType:
    """Which kind of reply the ``count``-th consecutive mention gets."""
    if count > FORGIVE_AFTER:
        return EventMessageType.MENTION_FORGIVE
    if count > ANGRY_AFTER:
        return EventMessageType.MENTION_ANGRY
    return EventMessageType.MENTION_NORMAL


def fill_mention(template: str, user_mention: str) -> str:
    # Plain replace, not str.format: content may legitimately contain other braces.
    return template.replace("{user_mention}", user_mention)


@dataclass(frozen=True, slots=True)
class MentionReply:
    mood: EventMessageType
    text: str


class MentionService:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def handle_mention(
        self, guild_id: int, user_id: int, locale: Locale, *, user_mention: str
    ) -> MentionReply | None:
        """Count the mention and pick AbbyBot's reply in the guild's language.

        Returns ``None`` (AbbyBot ignores them) when the user does not participate.
        """
        async with self._database.session() as session:
            users = UserRepository(session)
            if not await users.participates(user_id):
                return None
            await users.ensure([UserInfo(id=user_id)])
            counters = MentionCounterRepository(session)
            count = await counters.increment(guild_id, user_id, decay_after=MENTION_DECAY)
            mood = mood_for(count)
            if mood is EventMessageType.MENTION_FORGIVE:
                await counters.reset(guild_id, user_id)
            template = await ContentRepository(session).random_event_message(mood, locale.value)

        if template is None:
            template = t(f"mentions.fallback.{mood.value}", locale, user_mention="{user_mention}")
        return MentionReply(mood=mood, text=fill_mention(template, user_mention))
