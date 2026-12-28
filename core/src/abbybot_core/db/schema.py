"""Is the database ready for this version of the code?

Every application asks before starting. Without this, a forgotten ``alembic upgrade head`` shows
up later as a long "column does not exist" traceback in the middle of something else.
"""

import asyncio
import logging
import sys

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from abbybot_core.errors import AbbyBotError

log = logging.getLogger(__name__)

# Every migration in database/migrations/versions, oldest first. The applications are installed
# without those files, so the list lives here too; a test fails when a new one is missing.
REVISIONS = (
    "6cdccea45b18",
    "3eee85945d0e",
    "a4d17c9e52b3",
    "c81f0b6d2e94",
    "e7a3b5c81d06",
    "b2c94f7d1e60",
    "d41e8a6b3f27",
    "f5c7a92e4d18",
    "a83d5e1f7c26",
    "c2b94f6d8e13",
    "e7d1b3a95f42",
    "b6f20c8d4a17",
)


class SchemaOutdatedError(AbbyBotError):
    def __init__(self, pending: int) -> None:
        super().__init__(
            f"The database is not up to date: {pending} migration(s) pending.\n"
            "Run this and start again:\n\n    uv run alembic upgrade head\n"
        )
        self.pending = pending


def check_revision(current: str | None) -> None:
    """``current`` is the last migration of the database, None if it has none."""
    if current is None:
        raise SchemaOutdatedError(len(REVISIONS))
    if current not in REVISIONS:
        # Migrated by a newer version, as when updating without stopping: it may well work.
        log.warning("The database is at migration %s, unknown to this version", current)
        return
    pending = len(REVISIONS) - 1 - REVISIONS.index(current)
    if pending:
        raise SchemaOutdatedError(pending)


async def _current_revision(url: str) -> str | None:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            if await connection.scalar(text("SELECT to_regclass('alembic_version')")) is None:
                return None
            revision: str | None = await connection.scalar(
                text("SELECT version_num FROM alembic_version")
            )
            return revision
    finally:
        await engine.dispose()


async def check_schema(url: str) -> None:
    """Raise :class:`SchemaOutdatedError` if migrations are missing."""
    try:
        current = await _current_revision(url)
    except (OSError, SQLAlchemyError) as error:
        # Not what is being asked here: whoever needs the database will say it better.
        log.warning("Could not check the migrations of the database: %s", error)
        return
    check_revision(current)


def require_current_schema(url: str) -> None:
    """For the entry points: explain what to do and exit if migrations are missing."""
    try:
        asyncio.run(check_schema(url))
    except SchemaOutdatedError as error:
        sys.exit(str(error))
