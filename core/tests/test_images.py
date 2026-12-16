import uuid

import pytest

from abbybot_core.cache import MemoryCache
from abbybot_core.db import Database
from abbybot_core.db.models import JobStatus
from abbybot_core.errors import (
    ImageTooLargeError,
    RateLimitedError,
    UnsupportedImageError,
    UserOptedOutError,
)
from abbybot_core.images import MAX_INPUT_BYTES, ImageEffect, input_key, sniff_image_type
from abbybot_core.queue import PROCESS_IMAGE_JOB, MemoryQueue
from abbybot_core.services import ImageService, Services
from abbybot_core.storage import MemoryStorage

PNG = b"\x89PNG\r\n\x1a\n" + b"rest"


@pytest.mark.parametrize(
    ("data", "content_type"),
    [
        (PNG, "image/png"),
        (b"\xff\xd8\xff\xe0....", "image/jpeg"),
        (b"GIF89a....", "image/gif"),
        (b"RIFF\x00\x00\x00\x00WEBPVP8 ", "image/webp"),
        (b"%PDF-1.7", None),
        (b"", None),
    ],
)
def test_sniff_image_type(data: bytes, content_type: str | None) -> None:
    assert sniff_image_type(data) == content_type


@pytest.fixture
def storage() -> MemoryStorage:
    return MemoryStorage()


@pytest.fixture
def queue() -> MemoryQueue:
    return MemoryQueue()


@pytest.fixture
def images(database: Database, storage: MemoryStorage, queue: MemoryQueue) -> ImageService:
    return ImageService(database, storage, queue)


async def test_submit_stores_input_records_and_enqueues(
    images: ImageService, storage: MemoryStorage, queue: MemoryQueue
) -> None:
    job_id = await images.submit(guild_id=None, user_id=10, effect=ImageEffect.BLUR, data=PNG)
    state = await images.get(job_id)
    assert state is not None
    assert (state.status, state.effect) == (JobStatus.QUEUED, ImageEffect.BLUR)
    assert storage.objects[input_key(str(job_id))] == (PNG, "image/png")
    assert queue.jobs == [(PROCESS_IMAGE_JOB, (str(job_id),))]


async def test_submit_validates_input(images: ImageService, queue: MemoryQueue) -> None:
    with pytest.raises(ImageTooLargeError):
        await images.submit(
            guild_id=None, user_id=10, effect=ImageEffect.BLUR, data=PNG + b"x" * MAX_INPUT_BYTES
        )
    with pytest.raises(UnsupportedImageError):
        await images.submit(guild_id=None, user_id=10, effect=ImageEffect.BLUR, data=b"%PDF")
    assert queue.jobs == []


async def test_submit_enforces_a_cooldown(images: ImageService) -> None:
    await images.submit(guild_id=None, user_id=11, effect=ImageEffect.BLUR, data=PNG)
    with pytest.raises(RateLimitedError) as error:
        await images.submit(guild_id=None, user_id=11, effect=ImageEffect.BLUR, data=PNG)
    assert error.value.retry_after >= 1


async def test_opted_out_users_cannot_submit(images: ImageService, database: Database) -> None:
    await Services.build(database, MemoryCache()).users.opt_out(12)
    with pytest.raises(UserOptedOutError):
        await images.submit(guild_id=None, user_id=12, effect=ImageEffect.BLUR, data=PNG)


async def test_executor_lifecycle(images: ImageService, storage: MemoryStorage) -> None:
    job_id = await images.submit(guild_id=None, user_id=13, effect=ImageEffect.SEPIA, data=PNG)
    state = await images.start(job_id)
    assert state is not None
    assert await images.start(job_id) is None  # a job only runs once
    assert await images.read_input(state) == PNG

    await images.complete(state, b"result")
    done = await images.wait(job_id)
    assert done.status is JobStatus.SUCCEEDED
    assert await images.output(done) == b"result"
    assert input_key(str(job_id)) not in storage.objects  # input cleaned up

    await images.discard_output(done)
    assert storage.objects == {}


async def test_failed_jobs_keep_the_reason(images: ImageService) -> None:
    job_id = await images.submit(guild_id=None, user_id=14, effect=ImageEffect.INVERT, data=PNG)
    state = await images.start(job_id)
    assert state is not None
    await images.fail(state, "invalid_image")
    failed = await images.get(job_id)
    assert failed is not None
    assert (failed.status, failed.error) == (JobStatus.FAILED, "invalid_image")


async def test_unknown_jobs(images: ImageService) -> None:
    assert await images.get(uuid.uuid4()) is None
    assert await images.start(uuid.uuid4()) is None
