import os
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from abbybot_bot import heartbeat
from abbybot_bot.heartbeat import Heartbeat, StoppedAbruptlyError, Watchdog
from abbybot_core.status import EXPIRES_AFTER, BotStatus


class Board:
    def __init__(self) -> None:
        self.status: BotStatus | None = None

    async def announce(self, status: BotStatus) -> None:
        self.status = status

    async def withdraw(self) -> None:
        self.status = None

    async def read(self) -> BotStatus | None:
        return self.status


@pytest.fixture(autouse=True)
def alive_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    file = tmp_path / "alive"
    monkeypatch.setattr(heartbeat, "ALIVE_FILE", file)
    return file


def bot(*, ready: bool = True, closed: bool = False, latency: float = 0.0432) -> Any:
    shard = SimpleNamespace(is_closed=lambda: closed)
    return SimpleNamespace(is_ready=lambda: ready, shards={0: shard}, latency=latency)


async def test_connected_bot_is_announced(alive_file: Path) -> None:
    board = Board()
    await Heartbeat(bot(), board).beat()
    assert board.status == BotStatus(43)
    heartbeat.main()  # healthy: does not exit

    os.utime(alive_file, (time.time() - EXPIRES_AFTER - 5,) * 2)
    with pytest.raises(SystemExit):
        heartbeat.main()


async def test_an_abrupt_stop_is_reported_on_the_next_start(
    caplog: pytest.LogCaptureFixture,
) -> None:
    board = Board()
    first = Heartbeat(bot(), board)
    await first.check_last_stop()
    await first.beat()
    await board.withdraw()  # a normal stop
    await Heartbeat(bot(), board).check_last_stop()
    assert not caplog.records
    await first.beat()  # and then nothing: it crashed
    await Heartbeat(bot(), board).check_last_stop()
    (record,) = caplog.records
    assert record.exc_info and record.exc_info[0] is StoppedAbruptlyError


@pytest.mark.parametrize("state", [{"ready": False}, {"closed": True}])
async def test_disconnected_bot_is_not_announced(state: dict[str, bool]) -> None:
    board = Board()
    await Heartbeat(bot(**state), board).beat()
    assert board.status is None
    with pytest.raises(SystemExit):
        heartbeat.main()


async def test_unknown_latency() -> None:
    board = Board()
    await Heartbeat(bot(latency=float("nan")), board).beat()
    assert board.status == BotStatus(None)


async def test_a_stopped_bot_looks_offline_at_once() -> None:
    board = Board()
    beating = Heartbeat(bot(), board)
    beating.start()
    await beating.beat()
    await beating.stop()
    assert board.status is None
    with pytest.raises(SystemExit):
        heartbeat.main()


def test_watchdog_notices_a_frozen_loop() -> None:
    frozen = threading.Event()
    dog = Watchdog(frozen.set, limit=0.2)
    dog.start()
    for _ in range(8):
        time.sleep(0.05)
        dog.beat()
    assert not frozen.is_set()
    assert frozen.wait(1)
