"""Who may enter the internal panel (/admin on the website)."""

from datetime import datetime

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from abbybot_core.db.base import Base, Snowflake, TimestampMixin


class Admin(TimestampMixin, Base):
    """Someone who runs AbbyBot. Created with ``abbybot-admin``, never from the website."""

    __tablename__ = "admins"

    # Not a foreign key: they may not share any server with AbbyBot.
    user_id: Mapped[int] = mapped_column(Snowflake, primary_key=True, autoincrement=False)
    email: Mapped[str] = mapped_column(String(254))
    password_hash: Mapped[str] = mapped_column(String(255))
    last_login_at: Mapped[datetime | None]
