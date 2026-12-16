"""Shared fixtures.

Database tests need ``TEST_DATABASE_URL`` (environment or ``.env``) and are skipped without it.
Each test runs inside one outer transaction that is rolled back at the end: services still
"commit", but only to a savepoint, so nothing is ever persisted.
"""

import os
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from dotenv import dotenv_values
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from abbybot_core.cache import MemoryCache
from abbybot_core.db import Base, Database
from abbybot_core.db import models as _models  # noqa: F401  (registers every table)
from abbybot_core.seed import SeedReport, seed_languages

_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


def _test_database_url() -> str | None:
    url = os.environ.get("TEST_DATABASE_URL") or dotenv_values(_ENV_FILE).get("TEST_DATABASE_URL")
    return url or None


@pytest.fixture
async def database() -> AsyncIterator[Database]:
    url = _test_database_url()
    if url is None:
        pytest.skip("TEST_DATABASE_URL is not set")

    engine = create_async_engine(url, poolclass=NullPool)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        # PostgreSQL DDL is transactional: tables created here vanish with the rollback.
        await connection.run_sync(Base.metadata.create_all)
        database = Database(
            engine,
            async_sessionmaker[AsyncSession](
                bind=connection,
                expire_on_commit=False,
                join_transaction_mode="create_savepoint",
            ),
        )
        async with database.session() as session:
            await seed_languages(session, SeedReport())
        try:
            yield database
        finally:
            await transaction.rollback()
    await engine.dispose()


@pytest.fixture
def cache() -> MemoryCache:
    return MemoryCache()
