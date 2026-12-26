"""Who changed what in the dashboard."""

from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, ForeignKey, Identity, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from abbybot_core.db.base import Base, Snowflake


class SettingsChange(Base):
    """One module changed in one save. Only the newest ones of each guild are kept."""

    __tablename__ = "settings_changes"
    __table_args__ = (Index("ix_settings_changes_guild_id_id", "guild_id", "id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    guild_id: Mapped[int] = mapped_column(ForeignKey("guilds.id", ondelete="CASCADE"))
    # Empty for people who opted out of AbbyBot: the change is kept, but not who made it.
    user_id: Mapped[int | None] = mapped_column(Snowflake, index=True)
    user_name: Mapped[str | None] = mapped_column(String(100))
    module: Mapped[str] = mapped_column(String(32))  # a field of GuildConfig, or "general"
    changes: Mapped[dict[str, Any]] = mapped_column(JSONB)  # option -> [before, after]
    created_at: Mapped[datetime] = mapped_column(server_default=text("now()"))
