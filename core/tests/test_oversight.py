"""Blocked servers and the history of the internal panel, against a real PostgreSQL."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, select, update

from abbybot_core.db import Database
from abbybot_core.db.models import AdminAction, BlockedGuild, Guild
from abbybot_core.repositories import GuildInfo
from abbybot_core.repositories.guilds import GuildRepository
from abbybot_core.services import Action, ActionOutcome, MaintenanceService, OversightService
from abbybot_core.storage import MemoryStorage


@pytest.fixture
async def oversight(database: Database) -> OversightService:
    async with database.session() as session:
        for model in (AdminAction, BlockedGuild, Guild):
            await session.execute(delete(model))
    return OversightService(database)


async def _begin(oversight: OversightService, action: Action, reason: str = "spam") -> int:
    return await oversight.begin(
        action, admin_id=7, admin_name="marie", guild_id=1, guild_name="Home", reason=reason
    )


async def test_blocking_and_unblocking(oversight: OversightService) -> None:
    await _begin(oversight, Action.REMOVE)
    assert not await oversight.is_blocked(1)
    await _begin(oversight, Action.BLOCK)
    await _begin(oversight, Action.BLOCK, "more spam")
    assert await oversight.blocked_among([1, 2]) == {1}
    assert [(s.id, s.reason) for s in await oversight.blocked()] == [(1, "more spam")]
    assert await oversight.unblock(1, admin_id=8, admin_name="ryo")
    assert not await oversight.unblock(1, admin_id=8, admin_name="ryo")
    assert not await oversight.is_blocked(1)
    total, history = await oversight.history()
    assert total == 4
    assert [entry.action for entry in history] == ["unblock", "block", "block", "remove"]
    assert (history[0].admin_name, history[0].server_name) == ("ryo", "Home")


async def test_outcomes(oversight: OversightService) -> None:
    await oversight.finish(await _begin(oversight, Action.REMOVE), ActionOutcome.FAILED)
    await oversight.finish(await _begin(oversight, Action.BLOCK), ActionOutcome.PENDING)
    await _begin(oversight, Action.REMOVE)
    assert [e.outcome for e in (await oversight.history())[1]] == ["started", "pending", "failed"]
    await oversight.left(1)
    assert [e.outcome for e in (await oversight.history())[1]] == ["started", "done", "failed"]


async def test_unblocking_before_she_left(oversight: OversightService) -> None:
    await oversight.finish(await _begin(oversight, Action.BLOCK), ActionOutcome.PENDING)
    await oversight.unblock(1, admin_id=7, admin_name="marie")
    assert [e.outcome for e in (await oversight.history())[1]] == ["done", "cancelled"]


async def test_a_block_outlives_everything_else(
    oversight: OversightService, database: Database
) -> None:
    long_ago = datetime.now(UTC) - timedelta(days=366)
    await _begin(oversight, Action.BLOCK)
    async with database.session() as session:
        await GuildRepository(session).upsert(GuildInfo(1, "Home", 5, 10))
        await session.execute(update(Guild).values(left_at=long_ago))
        await session.execute(update(AdminAction).values(created_at=long_ago))
        await session.execute(update(BlockedGuild).values(blocked_at=long_ago))
        # Someone adds her again and she leaves: the clean-up is not delayed.
        await GuildRepository(session).mark_left(1)
    await MaintenanceService(database, MemoryStorage()).clean_up()
    async with database.session() as session:
        assert not (await session.scalars(select(Guild.id))).all()
    assert (await oversight.history())[0] == 0
    assert await oversight.is_blocked(1)
