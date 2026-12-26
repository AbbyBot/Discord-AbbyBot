"""Image processing requests: validated and stored here, executed by the worker.

Flow: ``submit`` (bot) -> queue -> ``start`` / ``complete`` / ``fail`` (worker) -> ``wait`` +
``output`` (bot). The database row is the source of truth, so any node can follow a job.
"""

import asyncio
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from abbybot_core.db import Database
from abbybot_core.db.models import JobStatus
from abbybot_core.errors import (
    ImageTooLargeError,
    RateLimitedError,
    UnsupportedImageError,
    UserOptedOutError,
)
from abbybot_core.images import (
    JOB_COOLDOWN_SECONDS,
    MAX_INPUT_BYTES,
    OUTPUT_CONTENT_TYPE,
    ImageEffect,
    input_key,
    output_key,
    sniff_image_type,
)
from abbybot_core.queue import PROCESS_IMAGE_JOB, JobQueue
from abbybot_core.repositories import UserRepository
from abbybot_core.repositories.jobs import ImageJobRepository
from abbybot_core.storage import Storage


@dataclass(frozen=True, slots=True)
class ImageJobState:
    id: uuid.UUID
    effect: ImageEffect
    status: JobStatus
    input_key: str
    output_key: str | None
    error: str | None

    @property
    def finished(self) -> bool:
        return self.status in {JobStatus.SUCCEEDED, JobStatus.FAILED}


class ImageService:
    def __init__(self, database: Database, storage: Storage, queue: JobQueue) -> None:
        self._database = database
        self._storage = storage
        self._queue = queue

    # --- requester side (bot) -------------------------------------------------------------

    async def submit(
        self, *, guild_id: int | None, user_id: int, effect: ImageEffect, data: bytes
    ) -> uuid.UUID:
        if len(data) > MAX_INPUT_BYTES:
            raise ImageTooLargeError(len(data), MAX_INPUT_BYTES)
        content_type = sniff_image_type(data)
        if content_type is None:
            raise UnsupportedImageError

        job_id = uuid.uuid4()
        async with self._database.session() as session:
            if not await UserRepository(session).participates(user_id):
                raise UserOptedOutError(user_id)
            jobs = ImageJobRepository(session)
            cooldown = timedelta(seconds=JOB_COOLDOWN_SECONDS)
            last = await jobs.last_created_at(user_id, within=cooldown)
            if last is not None:
                retry_after = (last + cooldown - datetime.now(UTC)).total_seconds()
                raise RateLimitedError(max(retry_after, 1.0))

            key = input_key(str(job_id))
            await self._storage.put(key, data, content_type=content_type)
            await jobs.create(
                job_id, guild_id=guild_id, user_id=user_id, kind=effect.value, input_key=key
            )
        # Enqueue only once the row is committed, so the worker always finds it.
        await self._queue.enqueue(PROCESS_IMAGE_JOB, str(job_id))
        return job_id

    async def get(self, job_id: uuid.UUID) -> ImageJobState | None:
        async with self._database.session() as session:
            job = await ImageJobRepository(session).get(job_id)
            if job is None:
                return None
            return ImageJobState(
                id=job.id,
                effect=ImageEffect(job.kind),
                status=job.status,
                input_key=job.input_key,
                output_key=job.output_key,
                error=job.error,
            )

    async def wait(self, job_id: uuid.UUID, *, interval: float = 0.5) -> ImageJobState:
        """Poll until the job finishes. Bound it with ``asyncio.timeout(...)``."""
        while True:
            state = await self.get(job_id)
            if state is not None and state.finished:
                return state
            await asyncio.sleep(interval)
            interval = min(interval * 1.5, 2.0)

    async def output(self, state: ImageJobState) -> bytes:
        if state.output_key is None:
            raise ValueError(f"Job {state.id} has no output")
        return await self._storage.get(state.output_key)

    async def discard_output(self, state: ImageJobState) -> None:
        """Delete the result once delivered (Discord keeps its own copy)."""
        if state.output_key is not None:
            await self._storage.delete(state.output_key)

    # --- executor side (worker) -----------------------------------------------------------

    async def start(self, job_id: uuid.UUID) -> ImageJobState | None:
        """Mark a queued job as running and return it (``None`` if unknown or not queued)."""
        state = await self.get(job_id)
        if state is None or state.status is not JobStatus.QUEUED:
            return None
        async with self._database.session() as session:
            await ImageJobRepository(session).set_status(job_id, JobStatus.RUNNING)
        return state

    async def read_input(self, state: ImageJobState) -> bytes:
        return await self._storage.get(state.input_key)

    async def complete(self, state: ImageJobState, result: bytes) -> None:
        key = output_key(str(state.id))
        await self._storage.put(key, result, content_type=OUTPUT_CONTENT_TYPE)
        async with self._database.session() as session:
            await ImageJobRepository(session).set_status(
                state.id, JobStatus.SUCCEEDED, output_key=key
            )
        await self._storage.delete(state.input_key)

    async def fail(self, state: ImageJobState, reason: str) -> None:
        async with self._database.session() as session:
            await ImageJobRepository(session).set_status(state.id, JobStatus.FAILED, error=reason)
        await self._storage.delete(state.input_key)
