"""AbbyBot's spontaneous reactions to what happens in a server (besides mentions)."""

import random

from abbybot_core.db import Database
from abbybot_core.db.models import EventMessageType
from abbybot_core.i18n import Locale
from abbybot_core.repositories import ContentRepository, UserRepository
from abbybot_core.services.mentions import fill_mention

# AbbyBot notices roughly one deleted message out of five.
DELETED_MESSAGE_CHANCE = 0.2


class ReactionService:
    def __init__(self, database: Database, rng: random.Random | None = None) -> None:
        self._database = database
        self._rng = rng or random.Random()

    async def deleted_message(
        self, user_id: int, locale: Locale, *, user_mention: str
    ) -> str | None:
        """A line about a deleted message, or ``None`` when AbbyBot lets it pass.

        Users who do not participate never get a reaction.
        """
        if self._rng.random() >= DELETED_MESSAGE_CHANCE:
            return None  # decided before touching the database
        async with self._database.session() as session:
            if not await UserRepository(session).participates(user_id):
                return None
            template = await ContentRepository(session).random_event_message(
                EventMessageType.MESSAGE_DELETED, locale.value
            )
        return None if template is None else fill_mention(template, user_mention)
