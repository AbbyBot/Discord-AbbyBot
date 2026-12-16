"""The worker job end to end, against the test database (skipped without TEST_DATABASE_URL)."""

import io
import os
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from dotenv import dotenv_values
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from abbybot_core.db import Base, Database
from abbybot_core.db import models as _models  # noqa: F401
from abbybot_core.db.models import JobStatus
from abbybot_core.images import ImageEffect
from abbybot_core.queue import MemoryQueue
from abbybot_core.services import ImageService
from abbybot_core.storage import MemoryStorage
from abbybot_worker.main import process_image

_ENV = Path(__file__).resolve().parents[2] / ".env"


@pytest.fixture
async def images() -> AsyncIterator[ImageService]:
    url = os.environ.get("TEST_DATABASE_URL") or dotenv_values(_ENV).get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    engine = create_async_engine(url, poolclass=NullPool)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        await connection.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker[AsyncSession](
            bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        try:
            yield ImageService(Database(engine, factory), MemoryStorage(), MemoryQueue())
        finally:
            await transaction.rollback()
    await engine.dispose()


def png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), (10, 20, 30)).save(buffer, format="PNG")
    return buffer.getvalue()


async def test_process_image_succeeds(images: ImageService) -> None:
    job_id = await images.submit(guild_id=None, user_id=21, effect=ImageEffect.INVERT, data=png())
    assert await process_image({"images": images}, str(job_id)) == "succeeded"
    state = await images.wait(job_id)
    assert state.status is JobStatus.SUCCEEDED
    result = Image.open(io.BytesIO(await images.output(state)))
    assert result.getpixel((0, 0))[:3] == (245, 235, 225)


async def test_process_image_rejects_broken_files(images: ImageService) -> None:
    broken = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    job_id = await images.submit(guild_id=None, user_id=22, effect=ImageEffect.BLUR, data=broken)
    assert await process_image({"images": images}, str(job_id)) == "failed"
    state = await images.wait(job_id)
    assert (state.status, state.error) == (JobStatus.FAILED, "invalid_image")


async def test_process_image_skips_duplicates(images: ImageService) -> None:
    job_id = await images.submit(guild_id=None, user_id=23, effect=ImageEffect.BLUR, data=png())
    await process_image({"images": images}, str(job_id))
    assert await process_image({"images": images}, str(job_id)) == "skipped"
