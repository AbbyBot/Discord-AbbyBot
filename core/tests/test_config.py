import pytest
from pydantic import ValidationError

from abbybot_core.config import CoreSettings

ASYNC_URL = "postgresql+asyncpg://user:pass@localhost:5432/db"


def test_reads_values_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", ASYNC_URL)
    monkeypatch.setenv("LOG_LEVEL", "debug")
    settings = CoreSettings(_env_file=None)  # type: ignore[call-arg]
    assert settings.database_url == ASYNC_URL
    assert settings.log_level == "DEBUG"


def test_rejects_a_sync_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    with pytest.raises(ValidationError, match="async driver"):
        CoreSettings(_env_file=None)  # type: ignore[call-arg]


def test_database_url_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError, match="database_url"):
        CoreSettings(_env_file=None)  # type: ignore[call-arg]
