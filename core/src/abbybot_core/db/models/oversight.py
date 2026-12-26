"""What the people who run AbbyBot do to servers from the internal panel."""

from datetime import datetime

from sqlalchemy import BigInteger, Identity, String, func
from sqlalchemy.orm import Mapped, mapped_column

from abbybot_core.db.base import Base, Snowflake


class BlockedGuild(Base):
    """A server AbbyBot may not be in. It outlives the data of the server, deleted 30 days later."""

    __tablename__ = "blocked_guilds"

    guild_id: Mapped[int] = mapped_column(Snowflake, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(100))
    reason: Mapped[str] = mapped_column(String(500))
    blocked_at: Mapped[datetime] = mapped_column(server_default=func.now())


class AdminAction(Base):
    """Who did what, and why. Kept after the server, and the account of the admin, are gone."""

    __tablename__ = "admin_actions"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    admin_id: Mapped[int] = mapped_column(Snowflake)
    admin_name: Mapped[str] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(16))
    outcome: Mapped[str] = mapped_column(String(16))
    guild_id: Mapped[int] = mapped_column(Snowflake)
    guild_name: Mapped[str] = mapped_column(String(100))
    reason: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)
