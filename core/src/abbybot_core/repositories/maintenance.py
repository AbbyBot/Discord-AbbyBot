import uuid
from collections.abc import Collection, Sequence
from datetime import timedelta

from sqlalchemy import delete, exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from abbybot_core.db.models import Guild, ImageJob, JobStatus, Member, MentionCounter, User

_UNFINISHED = (JobStatus.QUEUED, JobStatus.RUNNING)


class MaintenanceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def delete_guilds_left(self, before: timedelta) -> int:
        """Delete guilds AbbyBot left that long ago, with everything that belongs to them."""
        result = await self._session.execute(
            delete(Guild)
            .where(Guild.left_at < func.now() - before)
            .execution_options(synchronize_session=False)
        )
        return int(result.rowcount)  # type: ignore[attr-defined]

    async def delete_unrelated_users(self, before: timedelta) -> int:
        """Delete users who share no guild with AbbyBot and left nothing worth keeping.

        Never those who opted out (their row is what remembers it) or who saved their birthday.
        """
        result = await self._session.execute(
            delete(User)
            .where(
                User.participates.is_(True),
                User.birthday.is_(None),
                User.updated_at < func.now() - before,
                ~exists().where(Member.user_id == User.id),
                ~exists().where(MentionCounter.user_id == User.id),
            )
            .execution_options(synchronize_session=False)
        )
        return int(result.rowcount)  # type: ignore[attr-defined]

    async def fail_stuck_jobs(self, before: timedelta) -> int:
        """Give up on image jobs that a crash or a stopped worker left halfway."""
        result = await self._session.execute(
            update(ImageJob)
            .where(ImageJob.status.in_(_UNFINISHED), ImageJob.updated_at < func.now() - before)
            .values(
                status=JobStatus.FAILED,
                error="abandoned",
                finished_at=func.now(),
                updated_at=func.now(),
            )
            .execution_options(synchronize_session=False)
        )
        return int(result.rowcount)  # type: ignore[attr-defined]

    async def finished_jobs(
        self, before: timedelta, *, after_id: uuid.UUID | None, limit: int
    ) -> Sequence[uuid.UUID]:
        query = select(ImageJob.id).where(ImageJob.finished_at < func.now() - before)
        if after_id is not None:
            query = query.where(ImageJob.id > after_id)
        return (await self._session.scalars(query.order_by(ImageJob.id).limit(limit))).all()

    async def delete_jobs(self, ids: Collection[uuid.UUID]) -> None:
        await self._session.execute(
            delete(ImageJob)
            .where(ImageJob.id.in_(ids))
            .execution_options(synchronize_session=False)
        )
