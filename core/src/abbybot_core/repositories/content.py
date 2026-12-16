from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from abbybot_core.db.models import Dialogue, EventMessage, EventMessageType


class ContentRepository:
    """Read access to character content (dialogues and event messages)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def random_dialogue(self, category: str, locale: str) -> str | None:
        result: str | None = await self._session.scalar(
            select(Dialogue.message)
            .where(Dialogue.category == category, Dialogue.locale == locale)
            .order_by(func.random())
            .limit(1)
        )
        return result

    async def random_event_message(self, type_: EventMessageType, locale: str) -> str | None:
        result: str | None = await self._session.scalar(
            select(EventMessage.message)
            .where(EventMessage.type == type_, EventMessage.locale == locale)
            .order_by(func.random())
            .limit(1)
        )
        return result
