"""Servers AbbyBot may not be in, and the history of what her team did about servers."""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from abbybot_core.db import Database
from abbybot_core.repositories.oversight import OversightRepository


class Action(StrEnum):
    REMOVE = "remove"  # she leaves, but can be added again
    BLOCK = "block"
    UNBLOCK = "unblock"


class ActionOutcome(StrEnum):
    STARTED = "started"  # if it stays like this, something broke halfway
    DONE = "done"
    PENDING = "pending"  # blocked, but the bot was off: she leaves when she is back
    FAILED = "failed"
    CANCELLED = "cancelled"  # unblocked while it was pending


@dataclass(frozen=True, slots=True)
class BlockedServer:
    id: int
    name: str
    reason: str
    blocked_at: datetime


@dataclass(frozen=True, slots=True)
class ActionEntry:
    id: int
    admin_id: int
    admin_name: str
    action: str
    outcome: str
    server_id: int
    server_name: str
    reason: str | None
    at: datetime


class OversightService:
    PAGE = 50

    def __init__(self, database: Database) -> None:
        self._database = database

    async def is_blocked(self, guild_id: int) -> bool:
        return bool(await self.blocked_among([guild_id]))

    async def blocked_among(self, guild_ids: Collection[int]) -> set[int]:
        async with self._database.session() as session:
            return await OversightRepository(session).blocked_among(guild_ids)

    async def blocked(self) -> list[BlockedServer]:
        async with self._database.session() as session:
            return [
                BlockedServer(row.guild_id, row.name, row.reason, row.blocked_at)
                for row in await OversightRepository(session).blocked()
            ]

    async def begin(
        self,
        action: Action,
        *,
        admin_id: int,
        admin_name: str,
        guild_id: int,
        guild_name: str,
        reason: str,
    ) -> int:
        """Write down what is about to be done and, for a block, do it. Both or none."""
        async with self._database.session() as session:
            oversight = OversightRepository(session)
            if action is Action.BLOCK:
                await oversight.block(guild_id, guild_name, reason)
            return await oversight.add_action(
                admin_id=admin_id,
                admin_name=admin_name,
                action=action.value,
                outcome=ActionOutcome.STARTED.value,
                guild_id=guild_id,
                guild_name=guild_name,
                reason=reason,
            )

    async def finish(self, action_id: int, outcome: ActionOutcome) -> None:
        async with self._database.session() as session:
            await OversightRepository(session).set_outcome(action_id, outcome.value)

    async def left(self, guild_id: int) -> None:
        """AbbyBot is out of a blocked server at last."""
        pending, done = ActionOutcome.PENDING.value, ActionOutcome.DONE.value
        async with self._database.session() as session:
            await OversightRepository(session).settle(guild_id, pending, done)

    async def unblock(self, guild_id: int, *, admin_id: int, admin_name: str) -> bool:
        """``False`` if it was not blocked. AbbyBot does not come back by herself."""
        async with self._database.session() as session:
            oversight = OversightRepository(session)
            name = await oversight.unblock(guild_id)
            if name is None:
                return False
            pending, cancelled = ActionOutcome.PENDING.value, ActionOutcome.CANCELLED.value
            await oversight.settle(guild_id, pending, cancelled)
            await oversight.add_action(
                admin_id=admin_id,
                admin_name=admin_name,
                action=Action.UNBLOCK.value,
                outcome=ActionOutcome.DONE.value,
                guild_id=guild_id,
                guild_name=name,
            )
            return True

    async def history(self, page: int = 0) -> tuple[int, list[ActionEntry]]:
        """How many there are, and one page of them, the latest first."""
        async with self._database.session() as session:
            total, rows = await OversightRepository(session).actions(self.PAGE, page * self.PAGE)
            return total, [
                ActionEntry(
                    row.id,
                    row.admin_id,
                    row.admin_name,
                    row.action,
                    row.outcome,
                    row.guild_id,
                    row.guild_name,
                    row.reason,
                    row.created_at,
                )
                for row in rows
            ]
