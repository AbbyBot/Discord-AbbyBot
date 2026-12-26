"""Character content: event messages, per language."""

from enum import StrEnum

from sqlalchemy import CheckConstraint, Enum, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from abbybot_core.db.base import Base


class EventMessageType(StrEnum):
    """Situations in which AbbyBot reacts on her own."""

    MENTION_NORMAL = "mention_normal"
    MENTION_ANGRY = "mention_angry"
    MENTION_FORGIVE = "mention_forgive"
    MESSAGE_DELETED = "message_deleted"


class EventMessage(Base):
    """A line AbbyBot may say in a situation. ``{user_mention}`` is replaced when sent."""

    __tablename__ = "event_messages"
    __table_args__ = (
        CheckConstraint("length(btrim(message)) > 0", name="message_not_blank"),
        Index(None, "type", "locale"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[EventMessageType] = mapped_column(
        Enum(
            EventMessageType,
            name="event_message_type",
            values_callable=lambda enum: [member.value for member in enum],
        )
    )
    locale: Mapped[str] = mapped_column(ForeignKey("languages.code"))
    message: Mapped[str] = mapped_column(Text)
