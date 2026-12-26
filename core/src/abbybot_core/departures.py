"""Removing AbbyBot from a server: asked for in the dashboard, done by the bot."""

from enum import StrEnum
from typing import Protocol

from redis.asyncio import Redis

from abbybot_core.requests import BotRequest, RedisRequests

MAX_REASON_LENGTH = 300


class Departure(StrEnum):
    LEFT = "left"
    LEFT_SILENTLY = "left_silently"  # there was no channel where she could say it
    FAILED = "failed"


class DepartureRequest(BotRequest):
    user_name: str
    reason: str | None = None
    # The people who run AbbyBot asked for it. The server is not told which of them.
    by_team: bool = False
    announce: bool = True


class Departures(Protocol):
    async def leave(
        self, guild_id: int, user_id: int, user_name: str, reason: str | None
    ) -> Departure: ...

    async def expel(
        self, guild_id: int, admin_id: int, *, announce: bool, message: str | None
    ) -> Departure:
        """The same, when the people who run AbbyBot ask for it."""
        ...


class RedisDepartures(RedisRequests[DepartureRequest]):
    CHANNEL = "abbybot:departures"

    def __init__(self, redis: Redis) -> None:
        super().__init__(redis, DepartureRequest)

    async def leave(
        self, guild_id: int, user_id: int, user_name: str, reason: str | None
    ) -> Departure:
        request = DepartureRequest(
            guild_id=guild_id, user_id=user_id, user_name=user_name, reason=reason
        )
        return Departure(await self.ask(request))

    async def expel(
        self, guild_id: int, admin_id: int, *, announce: bool, message: str | None
    ) -> Departure:
        request = DepartureRequest(
            guild_id=guild_id,
            user_id=admin_id,
            user_name="",
            reason=message,
            by_team=True,
            announce=announce,
        )
        return Departure(await self.ask(request))
