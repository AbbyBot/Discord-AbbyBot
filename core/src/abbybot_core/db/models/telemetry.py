"""How AbbyBot is working, for the internal panel. Never who did something, or what they wrote."""

from datetime import date, datetime

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from abbybot_core.db.base import Base


class CommandUsage(Base):
    """How many times each command was used in a day (UTC), in all the servers together."""

    __tablename__ = "command_usage"

    day: Mapped[date] = mapped_column(primary_key=True)
    command: Mapped[str] = mapped_column(String(100), primary_key=True)
    outcome: Mapped[str] = mapped_column(String(16), primary_key=True)
    count: Mapped[int]


class ErrorGroup(Base):
    """Errors that are the same one: same kind, in the same place of the code."""

    __tablename__ = "error_groups"

    code: Mapped[str] = mapped_column(String(8), primary_key=True)  # what users are told
    source: Mapped[str] = mapped_column(String(16))  # bot, worker or api
    place: Mapped[str] = mapped_column(String(100))  # a command, an event or a module
    type: Mapped[str] = mapped_column(String(150))
    detail: Mapped[str | None] = mapped_column(String(100))
    location: Mapped[str] = mapped_column(String(250))
    trace: Mapped[str] = mapped_column(Text)
    version: Mapped[str] = mapped_column(String(32))  # the last one it happened in
    count: Mapped[int]
    first_at: Mapped[datetime]
    last_at: Mapped[datetime] = mapped_column(index=True)
    alerted: Mapped[bool]  # whether the team was told


class ErrorGuild(Base):
    """In which servers an error happened."""

    __tablename__ = "error_guilds"

    code: Mapped[str] = mapped_column(
        ForeignKey("error_groups.code", ondelete="CASCADE"), primary_key=True
    )
    guild_id: Mapped[int] = mapped_column(
        ForeignKey("guilds.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    count: Mapped[int]
    last_at: Mapped[datetime]
