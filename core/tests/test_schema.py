from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory

from abbybot_core.db.schema import (
    REVISIONS,
    SchemaOutdatedError,
    check_revision,
    check_schema,
    require_current_schema,
)

ROOT = Path(__file__).resolve().parents[2]


def test_every_migration_is_listed_in_order() -> None:
    scripts = ScriptDirectory.from_config(Config(ROOT / "alembic.ini"))
    newest_first = [script.revision for script in scripts.walk_revisions()]
    assert list(REVISIONS) == newest_first[::-1], "add the new migration to REVISIONS"


def test_an_up_to_date_database_is_accepted() -> None:
    check_revision(REVISIONS[-1])


@pytest.mark.parametrize(
    ("current", "pending"),
    [(None, len(REVISIONS)), (REVISIONS[0], len(REVISIONS) - 1), (REVISIONS[-2], 1)],
)
def test_missing_migrations_are_counted(current: str | None, pending: int) -> None:
    with pytest.raises(SchemaOutdatedError, match="alembic upgrade head") as caught:
        check_revision(current)
    assert caught.value.pending == pending


def test_a_newer_database_only_warns(caplog: pytest.LogCaptureFixture) -> None:
    check_revision("ffffffffffff")
    assert "unknown to this version" in caplog.text


async def test_an_unreachable_database_only_warns(caplog: pytest.LogCaptureFixture) -> None:
    await check_schema("postgresql+asyncpg://nobody:secret@127.0.0.1:1/nothing")
    assert "Could not check" in caplog.text
    assert "secret" not in caplog.text


def test_entry_points_exit_with_the_instructions(monkeypatch: pytest.MonkeyPatch) -> None:
    async def outdated(url: str) -> None:
        raise SchemaOutdatedError(3)

    monkeypatch.setattr("abbybot_core.db.schema.check_schema", outdated)
    with pytest.raises(SystemExit, match="3 migration"):
        require_current_schema("postgresql+asyncpg://unused")
