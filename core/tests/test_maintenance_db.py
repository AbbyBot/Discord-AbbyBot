"""Clean-up against a real PostgreSQL (skipped without TEST_DATABASE_URL)."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import delete, select, update

from abbybot_core.cache import MemoryCache
from abbybot_core.chores import RedisChores
from abbybot_core.db import Database
from abbybot_core.db.models import Guild, ImageJob, JobStatus, Member, User
from abbybot_core.guild_config import WelcomeConfig
from abbybot_core.images import input_key, output_key
from abbybot_core.repositories import GuildInfo, MemberInfo
from abbybot_core.services import (
    Actor,
    CleanupReport,
    MaintenanceService,
    OperationsService,
    Services,
)
from abbybot_core.storage import MemoryStorage

LONG_AGO = datetime.now(UTC) - timedelta(days=40)


def guild(id_: int) -> GuildInfo:
    return GuildInfo(id=id_, name=f"Guild {id_}", owner_id=1, member_count=1)


@pytest.fixture
def services(database: Database, cache: MemoryCache) -> Services:
    return Services.build(database, cache)


@pytest.fixture(autouse=True)
async def _start_empty(database: Database) -> None:
    """The database may hold other data. Rolled back with everything else (see conftest.py)."""
    async with database.session() as session:
        for model in (ImageJob, Guild, User):
            await session.execute(delete(model))


async def test_only_guilds_left_long_ago_are_deleted(
    services: Services, database: Database
) -> None:
    for id_ in (1, 2, 3):  # 1: still there, 2: just left, 3: left long ago
        member = MemberInfo(user_id=id_ * 10, username="u", display_name="U")
        await services.members.sync_guild(guild(id_), [member])
        await services.guilds.update(
            id_, modules={"welcome": WelcomeConfig(dm_enabled=True)}, actor=Actor(10, "Marie")
        )
    await services.guilds.mark_left(2)
    await services.guilds.mark_left(3)
    async with database.session() as session:
        await session.execute(update(Guild).where(Guild.id == 3).values(left_at=LONG_AGO))
        await session.execute(update(User).values(updated_at=LONG_AGO))

    report = await MaintenanceService(database, MemoryStorage()).clean_up()
    assert (report.guilds, report.users) == (1, 1)
    async with database.session() as session:
        assert set(await session.scalars(select(Guild.id))) == {1, 2}
        assert set(await session.scalars(select(Member.guild_id))) == {1, 2}
        assert set(await session.scalars(select(User.id))) == {10, 20}
    assert await services.guilds.history(3) == []
    assert len(await services.guilds.history(2)) == 1


async def test_choices_and_birthdays_of_users_are_kept(
    services: Services, database: Database
) -> None:
    await services.users.opt_out(1)
    await services.users.set_birthday(2, date(2000, 1, 1))
    async with database.session() as session:
        await session.execute(update(User).values(updated_at=LONG_AGO))
        session.add(User(id=3))  # new: maybe their guild is being synced right now
    report = await MaintenanceService(database, MemoryStorage()).clean_up()
    assert report.users == 0
    assert not await services.users.participates(1)


async def test_guilds_missing_at_startup_are_marked_as_left(services: Services) -> None:
    for id_ in (1, 2):
        await services.guilds.register(guild(id_))
    assert await services.guilds.mark_missing([2, 99]) == 1
    assert await services.guilds.active_ids([1, 2]) == {2}


async def _job(database: Database, storage: MemoryStorage, status: JobStatus, at: datetime) -> str:
    id_ = uuid.uuid4()
    finished = at if status in (JobStatus.SUCCEEDED, JobStatus.FAILED) else None
    async with database.session() as session:
        session.add(
            ImageJob(
                id=id_,
                user_id=1,
                kind="blur",
                status=status,
                input_key=input_key(str(id_)),
                created_at=at,
                updated_at=at,
                finished_at=finished,
            )
        )
    for key in (input_key(str(id_)), output_key(str(id_))):
        await storage.put(key, b"x", content_type="image/png")
    return str(id_)


async def test_image_jobs(database: Database) -> None:
    storage = MemoryStorage()
    await _job(database, storage, JobStatus.SUCCEEDED, LONG_AGO)
    stuck = await _job(database, storage, JobStatus.RUNNING, LONG_AGO)
    recent = await _job(database, storage, JobStatus.QUEUED, datetime.now(UTC))
    report = await MaintenanceService(database, storage).clean_up()
    assert (report.image_jobs, report.stuck_jobs) == (1, 1)
    async with database.session() as session:
        rows = await session.execute(select(ImageJob.id, ImageJob.status))
        # The stuck one failed just now: it is deleted tomorrow, like any other.
        assert {str(i): s for i, s in rows} == {
            stuck: JobStatus.FAILED,
            recent: JobStatus.QUEUED,
        }
    assert len(storage.objects) == 4


async def test_jobs_wait_when_their_files_cannot_be_deleted(database: Database) -> None:
    class Broken(MemoryStorage):
        async def delete(self, key: str) -> None:
            raise RuntimeError("storage is down")

    storage = Broken()
    await _job(database, storage, JobStatus.FAILED, LONG_AGO)
    report = await MaintenanceService(database, storage).clean_up()
    assert report.image_jobs == 0


async def test_image_jobs_in_total(database: Database) -> None:
    now = datetime.now(UTC)
    states = [
        (JobStatus.QUEUED, None, 0),
        (JobStatus.SUCCEEDED, None, 2),
        (JobStatus.SUCCEEDED, None, 4),
        (JobStatus.FAILED, "invalid_image", 1),
    ]
    async with database.session() as session:
        for status, error, seconds in states:
            session.add(
                ImageJob(
                    user_id=1,
                    kind="invert",
                    input_key="x",
                    status=status,
                    error=error,
                    created_at=now,
                    finished_at=now + timedelta(seconds=seconds) if seconds else None,
                )
            )
        session.add(
            ImageJob(
                user_id=1,
                kind="invert",
                input_key="x",
                status=JobStatus.FAILED,
                created_at=LONG_AGO,
                finished_at=LONG_AGO,
            )
        )
    totals = await OperationsService(database).image_jobs()
    assert (totals.waiting, totals.running, totals.done) == (1, 0, 2)
    assert (totals.failed, totals.seconds) == ({"invalid_image": 1}, 3.0)


async def test_the_last_clean_up_is_remembered() -> None:
    class Redis:
        saved: str | None = None

        async def set(self, key: str, value: str) -> None:
            self.saved = value

        async def get(self, key: str) -> str | None:
            return self.saved

    redis: Any = Redis()
    chores = RedisChores(redis)
    assert await chores.last_cleanup() is None
    await chores.record_cleanup(CleanupReport(1, 2, 3, 4))
    last = await chores.last_cleanup()
    assert last is not None and last.report == CleanupReport(1, 2, 3, 4)
