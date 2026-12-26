"""Errors and command counts: what is written down, and above all what is not."""

import logging
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import delete, select, text, update

from abbybot_core import telemetry as telemetry_module
from abbybot_core.db import Database
from abbybot_core.db.models import CommandUsage, ErrorGroup, ErrorGuild, Guild
from abbybot_core.error_reports import CODE_LENGTH, ErrorReport, describe_error
from abbybot_core.repositories import GuildInfo
from abbybot_core.repositories.guilds import GuildRepository
from abbybot_core.services import MaintenanceService, Outcome, TelemetryService
from abbybot_core.storage import MemoryStorage
from abbybot_core.telemetry import Telemetry

SECRET = "marie@example.com"


def _fail(message: str = SECRET) -> None:
    raise ValueError(message)


def _caught(call: Any, *args: Any) -> BaseException:
    try:
        call(*args)
    except BaseException as error:
        return error
    raise AssertionError("it should have failed")


def _report(error: BaseException, place: str = "/weather") -> ErrorReport:
    return describe_error(error, source="bot", place=place)


# --- reports -------------------------------------------------------------------------------------


def test_a_report_never_has_the_message() -> None:
    def wrapped() -> None:
        try:
            _fail()
        except ValueError as error:
            raise RuntimeError(f"failed for {SECRET}") from error

    report = _report(_caught(wrapped))
    assert SECRET not in repr(report)
    assert report.type == "RuntimeError"
    assert "Caused by: ValueError" in report.trace and "in _fail" in report.trace


def test_the_code_is_the_same_for_the_same_error() -> None:
    first, again = _report(_caught(_fail, "one")), _report(_caught(_fail, "two"))
    assert first.code == again.code and len(first.code) == CODE_LENGTH
    assert first.code != _report(_caught(_fail), place="/help").code
    assert first.code != _report(_caught(int, "x")).code


def test_details_are_only_known_codes() -> None:
    class DiscordError(Exception):
        status = 403
        code = 50013

    assert _report(DiscordError(SECRET)).detail == "HTTP 403, code 50013"
    assert _report(ConnectionRefusedError(111, SECRET)).detail == "ECONNREFUSED"
    assert _report(OSError(SECRET)).detail is None


def test_strange_errors_can_be_described() -> None:
    assert _report(ValueError()).location == "?:0 in ?"  # never raised
    group = ExceptionGroup("several", [ValueError(SECRET), KeyError(SECRET)])
    assert "ValueError" in _report(group).trace
    loop = ValueError()
    loop.__context__ = KeyError()
    loop.__context__.__context__ = loop
    assert _report(loop).trace.count("Caused by") == 1


# --- collecting ----------------------------------------------------------------------------------


@pytest.fixture
def logger() -> Iterator[logging.Logger]:
    logger = logging.getLogger("abbybot_test_telemetry")
    logger.propagate = False
    yield logger
    logger.handlers.clear()


def _log(logger: logging.Logger, message: str = "It failed", **extra: Any) -> None:
    try:
        _fail()
    except ValueError:
        logger.exception(message, extra=extra)


async def test_logged_errors_are_grouped_and_saved(
    database: Database, logger: logging.Logger
) -> None:
    async with database.session() as session:
        for model in (ErrorGroup, CommandUsage, Guild):
            await session.execute(delete(model))
        await GuildRepository(session).upsert(GuildInfo(1, "Home", 5, 10))
    telemetry = Telemetry(database, "bot")
    logger.addHandler(telemetry)
    _log(logger, guild_id=1)
    _log(logger, guild_id=1)
    _log(logger, guild_id=999)  # a server that is not in the database
    _log(logger, place="on_message")
    logger.error("Without an exception")
    logger.warning("Not serious", exc_info=ValueError())
    _log(logger, "Attempting a reconnect in %.2fs")  # routine
    telemetry.count("weather", Outcome.DONE)
    telemetry.count("weather", Outcome.DONE)
    telemetry.count("weather", Outcome.FAILED)
    telemetry.count("help", Outcome.REFUSED)
    await telemetry.save()
    _log(logger, guild_id=1)
    telemetry.count("weather", Outcome.DONE)
    await telemetry.save()

    service = TelemetryService(database)
    total, errors = await service.errors()
    assert total == 2 == await service.errors_lately()
    by_place = {error.place: error for error in errors}
    error = by_place["abbybot_test_telemetry"]
    assert (error.count, [(s.id, s.name, s.count) for s in error.servers]) == (4, [(1, "Home", 3)])
    assert by_place["on_message"].servers == []
    assert (await service.errors(search=f" {error.code.lower()} "))[0] == 1
    assert (await service.errors(search="%"))[0] == 0
    assert (await service.errors(page=1))[1] == []

    weather, help_ = await service.commands(1)
    assert (weather.command, weather.done, weather.refused, weather.failed) == ("weather", 3, 0, 1)
    assert (help_.command, help_.done, help_.refused) == ("help", 0, 1)


async def test_nothing_is_lost_while_the_database_is_down(logger: logging.Logger) -> None:
    class Service:
        down = True
        saved: Any = None

        async def save(self, usage: Any, errors: Any) -> None:
            if self.down:
                raise OSError("down")
            self.saved = dict(usage), list(errors)

    database: Any = None
    telemetry = Telemetry(database, "bot")
    service: Any = Service()
    telemetry._service = service
    logger.addHandler(telemetry)
    telemetry.count("help", Outcome.DONE)
    _log(logger, guild_id=1)
    await telemetry.save()
    telemetry.count("help", Outcome.DONE)
    _log(logger, guild_id=1)
    service.down = False
    await telemetry.save()
    usage, (error,) = service.saved
    assert list(usage.values()) == [2]
    assert (error.count, dict(error.guilds)) == (2, {1: 2})


async def test_memory_is_limited(logger: logging.Logger, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(telemetry_module, "MAX_ERRORS", 3)
    database: Any = None
    telemetry = Telemetry(database, "bot")
    logger.addHandler(telemetry)
    for number in range(10):
        _log(logger, place=f"place {number}")
    assert len(telemetry._errors) == 3


async def test_database_errors_say_their_code_and_not_the_row(database: Database) -> None:
    query = text("SELECT CAST(:value AS text)::int")
    with pytest.raises(Exception) as caught:
        async with database.session() as session:
            await session.execute(query, {"value": SECRET})
    assert SECRET in str(caught.value)
    report = _report(caught.value)
    assert report.detail == "SQLSTATE 22P02"
    assert SECRET not in repr(report)


async def test_errors_are_news_until_told_and_when_they_come_back(database: Database) -> None:
    async with database.session() as session:
        await session.execute(delete(ErrorGroup))
    service = TelemetryService(database)
    report, now = _report(ValueError()), datetime.now(UTC)

    async def happens(at: datetime) -> list[str]:
        await service.save({}, [telemetry_module.RepeatedError(report, at, 1)])
        return [error.code for error in await service.news()]

    assert await happens(now) == [report.code]
    assert await happens(now) == [report.code]  # nobody was told yet
    await service.told([report.code])
    assert await service.news() == []
    assert await happens(now + timedelta(hours=23)) == []
    assert await happens(now + timedelta(hours=46)) == []  # it never stopped for a day
    assert await happens(now + timedelta(hours=71)) == [report.code]


# --- forgetting ----------------------------------------------------------------------------------


async def test_old_telemetry_is_deleted(database: Database) -> None:
    async with database.session() as session:
        for model in (ErrorGroup, CommandUsage):
            await session.execute(delete(model))
    now = datetime.now(UTC)
    service = TelemetryService(database)
    usage = {((now - timedelta(days=age)).date(), "help", Outcome.DONE): 1 for age in (0, 300, 400)}
    old, recent = _report(ValueError(), "old"), _report(ValueError(), "recent")
    collected = [telemetry_module.RepeatedError(report, now, 1) for report in (old, recent)]
    await service.save(usage, collected)
    async with database.session() as session:
        await session.execute(
            update(ErrorGroup)
            .where(ErrorGroup.code == old.code)
            .values(last_at=now - timedelta(days=31))
        )
    await MaintenanceService(database, MemoryStorage()).clean_up()
    async with database.session() as session:
        assert list(await session.scalars(select(ErrorGroup.code))) == [recent.code]
        assert len((await session.scalars(select(CommandUsage.day))).all()) == 2
        assert not (await session.scalars(select(ErrorGuild.code))).all()
