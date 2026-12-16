"""``/tell_history``: random lines from Abby, by topic and language."""

from abbybot_core.db import Database
from abbybot_core.db.models import DialogueTopic
from abbybot_core.i18n import DEFAULT_LOCALE, Locale
from abbybot_core.repositories import ContentRepository


class DialogueService:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def random_dialogue(self, topic: DialogueTopic, locale: Locale) -> str | None:
        """A random line in ``locale``, falling back to English; ``None`` if there is none."""
        async with self._database.session() as session:
            repo = ContentRepository(session)
            message = await repo.random_dialogue(topic.value, locale.value)
            if message is None and locale is not DEFAULT_LOCALE:
                message = await repo.random_dialogue(topic.value, DEFAULT_LOCALE.value)
        return message
