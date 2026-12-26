"""Deletes data nobody needs any more. The worker runs it once a day."""

import asyncio
import logging
import uuid
from dataclasses import dataclass
from datetime import timedelta

from abbybot_core.db import Database
from abbybot_core.images import input_key, output_key
from abbybot_core.repositories.maintenance import MaintenanceRepository
from abbybot_core.repositories.oversight import OversightRepository
from abbybot_core.repositories.telemetry import TelemetryRepository
from abbybot_core.storage import Storage

log = logging.getLogger(__name__)

# Guilds can invite AbbyBot back during this time and find everything as it was.
KEEP_LEFT_GUILDS = timedelta(days=30)
KEEP_IMAGE_JOBS = timedelta(days=1)
KEEP_ERRORS = timedelta(days=30)  # since the last time each one happened
KEEP_USAGE = timedelta(days=365)
KEEP_ACTIONS = timedelta(days=365)  # of the internal panel
STUCK_JOB = timedelta(hours=1)  # the worker allows a job one minute
BATCH = 200


@dataclass(frozen=True, slots=True)
class CleanupReport:
    guilds: int
    users: int
    stuck_jobs: int
    image_jobs: int


class MaintenanceService:
    def __init__(self, database: Database, storage: Storage) -> None:
        self._database = database
        self._storage = storage

    async def clean_up(self) -> CleanupReport:
        async with self._database.session() as session:
            repo = MaintenanceRepository(session)
            guilds = await repo.delete_guilds_left(KEEP_LEFT_GUILDS)
            users = await repo.delete_unrelated_users(KEEP_LEFT_GUILDS)
            stuck = await repo.fail_stuck_jobs(STUCK_JOB)
            await TelemetryRepository(session).forget(errors=KEEP_ERRORS, usage=KEEP_USAGE)
            await OversightRepository(session).forget_actions(KEEP_ACTIONS)
        return CleanupReport(guilds, users, stuck, await self._delete_image_jobs())

    async def _delete_image_jobs(self) -> int:
        deleted = 0
        last: uuid.UUID | None = None
        while True:
            async with self._database.session() as session:
                jobs = await MaintenanceRepository(session).finished_jobs(
                    KEEP_IMAGE_JOBS, after_id=last, limit=BATCH
                )
            if not jobs:
                return deleted
            last = jobs[-1]
            # Files go first: without the row, nobody would know about a file that is left.
            clean = [job for job in jobs if await self._delete_files(job)]
            async with self._database.session() as session:
                await MaintenanceRepository(session).delete_jobs(clean)
            deleted += len(clean)

    async def _delete_files(self, job: uuid.UUID) -> bool:
        """Usually they are gone already; deleting them again is harmless."""
        try:
            await asyncio.gather(
                self._storage.delete(input_key(str(job))),
                self._storage.delete(output_key(str(job))),
            )
        except Exception as error:
            log.warning("Could not delete the files of image job %s: %r", job, error)
            return False
        return True
