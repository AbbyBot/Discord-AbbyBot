"""User-level data and participation (privacy) choices.

Participation is opt-out. A user who opts out has every stored detail erased (memberships,
mention counters, username, birthday, their name in the settings history) and is ignored by every
feature until they opt back in. Only moderation is an exception: see ``MemberWarning``.
Features must check :meth:`UserService.participates` (or filter through the repositories) before
storing or acting on anything about a user.
"""

from datetime import date

from abbybot_core.cache import Cache
from abbybot_core.db import Database
from abbybot_core.errors import UserOptedOutError
from abbybot_core.repositories import UserInfo, UserRepository
from abbybot_core.signals import Signals


class UserService:
    PARTICIPATION_TTL = 300.0

    def __init__(self, database: Database, cache: Cache, signals: Signals | None = None) -> None:
        self._database = database
        self._cache = cache
        self._signals = signals

    @staticmethod
    def _cache_key(user_id: int) -> str:
        return f"user:{user_id}:participates"

    async def participates(self, user_id: int) -> bool:
        cached = await self._cache.get(self._cache_key(user_id))
        if isinstance(cached, bool):
            return cached
        async with self._database.session() as session:
            value = await UserRepository(session).participates(user_id)
        await self._cache.set(self._cache_key(user_id), value, ttl=self.PARTICIPATION_TTL)
        return value

    async def forget(self, user_id: int) -> None:
        """Drop the cached choice, because another process changed it."""
        await self._cache.delete(self._cache_key(user_id))

    async def _announce(self, user_id: int) -> None:
        if self._signals is not None:
            await self._signals.user_changed(user_id)

    async def opt_out(self, user_id: int) -> None:
        async with self._database.session() as session:
            await UserRepository(session).opt_out(user_id)
        await self._cache.set(self._cache_key(user_id), False, ttl=self.PARTICIPATION_TTL)
        await self._announce(user_id)

    async def opt_in(self, user_id: int) -> None:
        async with self._database.session() as session:
            await UserRepository(session).opt_in(user_id)
        await self._cache.set(self._cache_key(user_id), True, ttl=self.PARTICIPATION_TTL)
        await self._announce(user_id)

    async def get_birthday(self, user_id: int) -> date | None:
        async with self._database.session() as session:
            return await UserRepository(session).get_birthday(user_id)

    async def set_birthday(self, user_id: int, birthday: date | None) -> None:
        """Store (or clear, with ``None``) a birthday. Raises if the user does not participate."""
        async with self._database.session() as session:
            repo = UserRepository(session)
            if not await repo.participates(user_id):
                raise UserOptedOutError(user_id)
            await repo.ensure([UserInfo(id=user_id)])
            await repo.set_birthday(user_id, birthday)
