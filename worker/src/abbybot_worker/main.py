"""The AbbyBot worker: runs background jobs from the Redis queue.

Start it with ``uv run abbybot-worker``. Run as many workers as needed; they share the queue.
"""

import asyncio
import logging
import uuid
from typing import Any, ClassVar

from arq import cron, run_worker
from arq.connections import RedisSettings

from abbybot_core.chores import Chores, RedisChores
from abbybot_core.config import CoreSettings, get_core_settings
from abbybot_core.db import Database
from abbybot_core.db.schema import require_current_schema
from abbybot_core.images import ImageEffect
from abbybot_core.log import configure_logging
from abbybot_core.queue import PROCESS_IMAGE_JOB, MemoryQueue
from abbybot_core.services import ImageService, MaintenanceService
from abbybot_core.storage import S3Storage
from abbybot_core.telemetry import Telemetry
from abbybot_worker.effects import InvalidImageError, apply_effect

log = logging.getLogger("abbybot_worker")


async def process_image(ctx: dict[str, Any], job_id: str) -> str:
    images: ImageService = ctx["images"]
    state = await images.start(uuid.UUID(job_id))
    if state is None:
        log.warning("Image job %s is unknown or already handled", job_id)
        return "skipped"
    try:
        data = await images.read_input(state)
        result = await asyncio.to_thread(apply_effect, data, ImageEffect(state.effect))
    except InvalidImageError as error:
        log.info("Image job %s: invalid image (%s)", job_id, error)
        await images.fail(state, "invalid_image")
        return "failed"
    except Exception:
        log.exception("Image job %s crashed", job_id)
        await images.fail(state, "internal_error")
        return "failed"
    await images.complete(state, result)
    log.info("Image job %s done (%s, %d bytes)", job_id, state.effect, len(result))
    return "succeeded"


async def clean_up(ctx: dict[str, Any]) -> str:
    maintenance: MaintenanceService = ctx["maintenance"]
    report = await maintenance.clean_up()
    chores: Chores = ctx["chores"]
    await chores.record_cleanup(report)
    log.info(
        "Clean-up: deleted %d guilds, %d users and %d image jobs; %d image jobs were stuck",
        report.guilds,
        report.users,
        report.image_jobs,
        report.stuck_jobs,
    )
    return "done"


async def startup(ctx: dict[str, Any]) -> None:
    settings: CoreSettings = ctx.get("settings") or get_core_settings()
    configure_logging(settings.log_level)
    database = Database.connect(settings.database_url, echo=settings.database_echo)
    telemetry = ctx["telemetry"] = Telemetry(database, "worker")
    telemetry.start()
    storage = S3Storage.from_settings(settings)
    await storage.open()
    await storage.ensure_bucket()
    ctx.update(database=database, storage=storage)
    # The worker never enqueues image jobs, so it does not need a real queue here.
    ctx["images"] = ImageService(database, storage, MemoryQueue())
    ctx["maintenance"] = MaintenanceService(database, storage)
    ctx["chores"] = RedisChores(ctx["redis"])
    log.info("Worker ready")


async def shutdown(ctx: dict[str, Any]) -> None:
    if "storage" in ctx:
        await ctx["storage"].close()
    if "telemetry" in ctx:
        await ctx["telemetry"].stop()
    if "database" in ctx:
        await ctx["database"].dispose()


class WorkerSettings:
    functions: ClassVar[list[Any]] = [process_image]
    # Every day, and when starting in case the worker is not on at that hour. One worker does it.
    cron_jobs: ClassVar[list[Any]] = [
        cron(clean_up, hour=4, minute=17, run_at_startup=True, timeout=600)
    ]
    on_startup = startup
    on_shutdown = shutdown
    max_jobs = 4
    health_check_interval = 60  # seconds; the internal panel shows whether it is running
    job_timeout = 60
    max_tries = 1  # image jobs are not retried: the user gets an error and can try again


def main() -> None:
    settings = get_core_settings()
    configure_logging(settings.log_level)
    require_current_schema(settings.database_url)
    assert process_image.__name__ == PROCESS_IMAGE_JOB
    # arq types its settings as a base class it never requires subclassing.
    run_worker(
        WorkerSettings,  # type: ignore[arg-type]
        redis_settings=RedisSettings.from_dsn(settings.redis_url),
    )


if __name__ == "__main__":
    main()
