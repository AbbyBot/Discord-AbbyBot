"""Languages, guilds (Discord servers) and guild memberships."""

from datetime import date, datetime
from typing import Any

from sqlalchemy import ForeignKey, String, text, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from abbybot_core.db.base import Base, Snowflake, TimestampMixin
from abbybot_core.i18n import DEFAULT_LOCALE


class Language(Base):
    """A language AbbyBot can speak. Rows mirror :class:`abbybot_core.i18n.Locale`."""

    __tablename__ = "languages"

    code: Mapped[str] = mapped_column(String(8), primary_key=True)
    name: Mapped[str] = mapped_column(String(45))


class Guild(TimestampMixin, Base):
    """A Discord server AbbyBot is (or was) in. Replaces the legacy ``server_settings`` table."""

    __tablename__ = "guilds"

    id: Mapped[int] = mapped_column(Snowflake, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(100))
    owner_id: Mapped[int] = mapped_column(Snowflake)
    member_count: Mapped[int] = mapped_column(server_default=text("0"))
    locale: Mapped[str] = mapped_column(
        ForeignKey("languages.code"), server_default=DEFAULT_LOCALE.value
    )
    events_enabled: Mapped[bool] = mapped_column(server_default=true())
    # Event modules (welcome, autorole, logs...). See abbybot_core.guild_config.GuildConfig.
    settings: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    # The last day, on the guild's clock, when birthdays were celebrated.
    birthdays_on: Mapped[date | None]
    joined_at: Mapped[datetime] = mapped_column(server_default=text("now()"))
    # Set when AbbyBot is removed from the guild; cleared if it is added back.
    left_at: Mapped[datetime | None]


class Member(TimestampMixin, Base):
    """A user's membership in a guild: the many-to-many link between ``users`` and ``guilds``.

    Holds only guild-specific data; user-level data (username, birthday) lives in ``users``.
    Only users who participate have memberships.
    """

    __tablename__ = "members"

    guild_id: Mapped[int] = mapped_column(
        ForeignKey("guilds.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    display_name: Mapped[str] = mapped_column(String(100))
    joined_at: Mapped[datetime | None]
    is_active: Mapped[bool] = mapped_column(server_default=true())
