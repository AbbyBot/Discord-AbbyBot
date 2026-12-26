"""Warnings moderators give to members."""

from datetime import datetime

from sqlalchemy import BigInteger, ForeignKey, Identity, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from abbybot_core.db.base import Base, Snowflake

REASON_LENGTH = 400


class MemberWarning(Base):
    """Kept until a moderator removes it, also if the member leaves or opts out of AbbyBot."""

    __tablename__ = "member_warnings"
    __table_args__ = (Index("ix_member_warnings_guild_id_user_id", "guild_id", "user_id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    guild_id: Mapped[int] = mapped_column(ForeignKey("guilds.id", ondelete="CASCADE"))
    # Not a reference to ``users``: opting out must not erase a server's moderation records.
    user_id: Mapped[int] = mapped_column(Snowflake)
    user_name: Mapped[str] = mapped_column(String(100))
    # Empty once the moderator opts out of AbbyBot.
    moderator_id: Mapped[int | None] = mapped_column(Snowflake, index=True)
    moderator_name: Mapped[str | None] = mapped_column(String(100))
    reason: Mapped[str | None] = mapped_column(String(REASON_LENGTH))
    created_at: Mapped[datetime] = mapped_column(server_default=text("now()"))
