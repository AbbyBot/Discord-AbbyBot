"""Discord users known to AbbyBot, independent of any guild."""

from datetime import date, datetime

from sqlalchemy import String, true
from sqlalchemy.orm import Mapped, mapped_column

from abbybot_core.db.base import Base, Snowflake, TimestampMixin


class User(TimestampMixin, Base):
    """A Discord user. Guild memberships live in ``members`` (many-to-many with ``guilds``).

    Participation is opt-out: users take part by default and can leave at any time. When a user
    does not participate, AbbyBot keeps only this row (ID + flag, so the choice is remembered),
    deletes everything else about them and ignores them in every feature.
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Snowflake, primary_key=True, autoincrement=False)
    username: Mapped[str | None] = mapped_column(String(100))
    participates: Mapped[bool] = mapped_column(server_default=true())
    # Day and month only: see abbybot_core.services.birthdays.
    birthday: Mapped[date | None] = mapped_column(index=True)
    opted_out_at: Mapped[datetime | None]
