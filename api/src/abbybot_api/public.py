"""What anyone can see, without signing in: the status page of the website."""

import asyncio
import time

from fastapi import APIRouter, Request
from pydantic import BaseModel

from abbybot_api.deps import Context, ContextDep

router = APIRouter(prefix="/api/public", tags=["public"])

KEEP = 30  # seconds: however many people look, the database is asked twice a minute


class PublicStatus(BaseModel):
    online: bool
    latency_ms: int | None
    servers: int
    members: int


class PublicStatusCache:
    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._latest: tuple[float, PublicStatus] | None = None

    async def get(self, context: Context) -> PublicStatus:
        async with self._lock:
            if self._latest is None or time.monotonic() - self._latest[0] >= KEEP:
                status = await context.status.read()
                servers, members = await context.guilds.totals()
                latest = PublicStatus(
                    online=status is not None,
                    latency_ms=status.latency_ms if status else None,
                    servers=servers,
                    members=members,
                )
                self._latest = (time.monotonic(), latest)
            return self._latest[1]


@router.get("/status")
async def public_status(request: Request, context: ContextDep) -> PublicStatus:
    cache: PublicStatusCache = request.app.state.public_status
    return await cache.get(context)
