import uuid
from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from abbybot_core.db.models import ImageJob, JobStatus


class ImageJobRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self, job_id: uuid.UUID, *, guild_id: int | None, user_id: int, kind: str, input_key: str
    ) -> None:
        self._session.add(
            ImageJob(
                id=job_id,
                guild_id=guild_id,
                user_id=user_id,
                kind=kind,
                input_key=input_key,
                status=JobStatus.QUEUED,
            )
        )
        await self._session.flush()

    async def get(self, job_id: uuid.UUID) -> ImageJob | None:
        return await self._session.get(ImageJob, job_id)

    async def last_created_at(self, user_id: int, *, within: timedelta) -> datetime | None:
        """When the user's most recent job was created, if it was within ``within``."""
        result: datetime | None = await self._session.scalar(
            select(func.max(ImageJob.created_at)).where(
                ImageJob.user_id == user_id, ImageJob.created_at > func.now() - within
            )
        )
        return result

    async def set_status(self, job_id: uuid.UUID, status: JobStatus, **values: object) -> None:
        finished = {"finished_at": func.now()} if status in _FINAL else {}
        await self._session.execute(
            update(ImageJob)
            .where(ImageJob.id == job_id)
            .values(status=status, updated_at=func.now(), **finished, **values)
        )


_FINAL = frozenset({JobStatus.SUCCEEDED, JobStatus.FAILED})
