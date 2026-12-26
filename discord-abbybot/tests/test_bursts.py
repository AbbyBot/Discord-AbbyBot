import asyncio
from typing import Any

import discord
import pytest

from abbybot_bot.ui.bursts import MAX_CHARACTERS, BurstGate, EmbedOutbox
from abbybot_core.deliveries import Delivery
from abbybot_core.i18n import Locale


async def ignore(source: object, result: Delivery) -> None: ...


class Channel:
    id = 1

    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []

    async def send(self, **message: Any) -> None:
        self.sent.append(message)


async def test_outbox_sends_by_itself_and_then_starts_over(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(EmbedOutbox, "INTERVAL", 0.01)
    outbox, channel = EmbedOutbox(ignore), Channel()
    target: Any = channel
    for _ in range(3):
        await outbox.send(target, discord.Embed(title="x"), Locale.EN, 1)
    assert len(channel.sent) == 1
    await asyncio.sleep(0.1)
    assert [len(message["embeds"]) for message in channel.sent] == [1, 2]
    await outbox.send(target, discord.Embed(title="x"), Locale.EN, 1)
    assert len(channel.sent) == 3  # quiet again: no waiting
    await outbox.close()


async def test_outbox_respects_the_size_limit_and_counts_the_excess(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(EmbedOutbox, "MAX_WAITING", 4)
    outbox, channel = EmbedOutbox(ignore), Channel()
    target: Any = channel
    for _ in range(8):
        await outbox.send(target, discord.Embed(description="x" * 2500), Locale.EN, 1)
    await outbox.flush()
    for message in channel.sent:
        assert sum(map(len, message["embeds"])) <= MAX_CHARACTERS
    assert sum(len(message["embeds"]) for message in channel.sent) == 5
    assert "**3**" in channel.sent[-1]["content"]


def test_gate_opens_again_when_things_calm_down() -> None:
    gate = BurstGate()
    assert [gate.admit("a", now=100 + n) for n in range(7)] == [True] * 5 + [False] * 2
    assert gate.admit("b", now=106)  # each guild on its own
    assert not gate.admit("a", now=107)
    assert gate.admit("a", now=130)


async def test_gate_reports_by_itself(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(BurstGate, "REPORT_AFTER", 0.01)
    gate, reports = BurstGate(), []

    async def report(count: int) -> None:
        reports.append(count)

    for _ in range(3):
        gate.hold("a", report)
    await asyncio.sleep(0.05)
    gate.hold("a", report)
    await asyncio.sleep(0.05)
    assert reports == [3, 1]
