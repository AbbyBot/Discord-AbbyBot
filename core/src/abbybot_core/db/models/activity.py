"""Per-user activity tracked by AbbyBot."""

from datetime import datetime

from sqlalchemy import ForeignKey, text
from sqlalchemy.orm import Mapped, mapped_column

from abbybot_core.db.base import Base


class MentionCounter(Base):
    """How many times a user has mentioned AbbyBot recently in a guild (drives her mood)."""

    __tablename__ = "mention_counters"

    guild_id: Mapped[int] = mapped_column(
        ForeignKey("guilds.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    count: Mapped[int] = mapped_column(server_default=text("0"))
    last_mention_at: Mapped[datetime] = mapped_column(server_default=text("now()"))
