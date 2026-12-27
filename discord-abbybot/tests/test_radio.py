"""/radio: sharing stations between servers, and who can control it."""

import asyncio
import queue
import threading
import time
from collections.abc import Callable, Iterator
from types import SimpleNamespace
from typing import Any

import discord
import pytest
from discord.opus import OPUS_SILENCE

from abbybot_bot import radio as engine
from abbybot_bot.cogs import radio as cog_module
from abbybot_bot.cogs.radio import RadioCog, Session, voice_channel_for
from abbybot_bot.radio import CUSHION, STATIONS, Radio, Station
from abbybot_bot.ui.errors import RefusedError
from abbybot_core.errors import ExternalUnavailableError

STATION, OTHER = list(STATIONS.values())[:2]


def until(condition: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 5
    while not condition():
        assert time.monotonic() < deadline, "it never happened"
        time.sleep(0.005)


class FakeStream:
    def __init__(self, *packets: bytes) -> None:
        self.queue: queue.Queue[bytes | None] = queue.Queue()
        self.closed = threading.Event()
        for packet in packets:
            self.queue.put(packet)

    def packets(self) -> Iterator[bytes]:
        while (packet := self.queue.get(timeout=5)) is not None:
            yield packet

    def close(self) -> None:
        self.closed.set()
        self.queue.put(None)


class FakeStations:
    """Counts the connections. ``down``: they end without any audio."""

    def __init__(self, down: bool = False) -> None:
        self.down = down
        self.streams: list[FakeStream] = []

    def __call__(self, station: Station) -> FakeStream:
        stream = FakeStream(*([] if self.down else [b"audio"] * CUSHION))
        if self.down:
            stream.close()
        self.streams.append(stream)
        return stream


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(engine, "MAX_RETRY_DELAY", 0.001)


def test_stations_are_safe_choices() -> None:
    assert 0 < len(STATIONS) <= 25  # the most that Discord accepts
    assert all(s.url.startswith("https://") for s in STATIONS.values())


def test_servers_share_a_station() -> None:
    stations = FakeStations()
    radio = Radio(stations)
    first, second = radio.listen(STATION), radio.listen(STATION)
    assert first.wait_for_audio(5) and second.wait_for_audio(5)
    assert len(stations.streams) == 1

    first.cleanup()
    first.cleanup()  # discord.py may do it twice
    assert radio.live == [STATION.key] and not stations.streams[0].closed.is_set()
    second.cleanup()
    assert radio.live == [] and stations.streams[0].closed.is_set()


def test_silence_while_the_audio_is_late() -> None:
    stations = FakeStations()
    radio = Radio(stations)
    listener = radio.listen(STATION)
    until(lambda: len(listener._buffer) == CUSHION)
    assert [listener.read() for _ in range(CUSHION)] == [b"audio"] * CUSHION
    assert listener.read() == OPUS_SILENCE
    stations.streams[0].queue.put(b"one")
    until(lambda: len(listener._buffer) == 1)
    assert listener.read() == OPUS_SILENCE  # waits for a cushion again
    radio.close()


def test_connects_again_when_the_station_drops() -> None:
    stations = FakeStations()
    radio = Radio(stations)
    listener = radio.listen(STATION)
    assert listener.wait_for_audio(5)
    stations.streams[0].queue.put(None)
    until(lambda: len(stations.streams) == 2)
    until(lambda: len(listener._buffer) == 2 * CUSHION)
    radio.close()
    until(lambda: stations.streams[1].closed.is_set())


def test_gives_up_on_a_station_that_is_down() -> None:
    stations = FakeStations(down=True)
    radio = Radio(stations)
    listener = radio.listen(STATION)
    assert not listener.wait_for_audio(5)
    assert len(stations.streams) == engine.ATTEMPTS
    assert listener.read() == b"" and radio.live == []


# --- the command ---------------------------------------------------------------------------------


class Voice:
    def __init__(self, channel: Any) -> None:
        self.channel = channel
        self.connected = True
        self.source: Any = None
        self.after: Any = None

    def is_connected(self) -> bool:
        return self.connected

    def play(self, source: Any, *, after: Any) -> None:
        self.source, self.after = source, after

    def stop(self) -> None:
        if self.source is not None:
            source, after = self.source, self.after
            self.source = None
            after(None)
            source.cleanup()

    async def move_to(self, channel: Any, **_: Any) -> None:
        self.channel.members.remove(self.channel.guild.me)
        self._enter(channel)

    async def disconnect(self, *, force: bool) -> None:
        self.stop()
        self.connected = False
        self.channel.members.remove(self.channel.guild.me)
        self.channel.guild.me.voice = self.channel.guild.voice_client = None

    def _enter(self, channel: Any) -> None:
        self.channel = channel
        channel.members.append(channel.guild.me)
        channel.guild.me.voice = SimpleNamespace(channel=channel)


class World:
    def __init__(self, max_servers: int = 5, down: bool = False) -> None:
        me = SimpleNamespace(bot=True, voice=None)
        self.guild: Any = SimpleNamespace(id=1, me=me, voice_client=None)
        self.stations = FakeStations(down)
        bot: Any = SimpleNamespace(settings=SimpleNamespace(radio_max_servers=max_servers))
        self.cog = RadioCog(bot)
        self.cog.radio = Radio(self.stations)

    def channel(self, *people: Any, limit: int = 0, **denied: bool) -> Any:
        channel: Any = discord.Object(1)
        allowed = {"view_channel": True, "connect": True, "speak": True, "move_members": False}

        class Channel(discord.VoiceChannel):
            __slots__ = ("__dict__",)
            members: Any = None

            def __init__(self) -> None:
                pass

            def permissions_for(self, _: Any) -> Any:
                return SimpleNamespace(**(allowed | denied))

            async def connect(self, **_: Any) -> Any:
                voice = self.guild.voice_client = Voice(self)
                voice._enter(self)
                return voice

        channel = Channel()
        channel.id = id(channel)
        channel.guild, channel.members, channel.user_limit = self.guild, list(people), limit
        for person in people:
            person.voice = SimpleNamespace(channel=channel)
        return channel


def person() -> Any:
    member: Any = object.__new__(type("Member", (discord.Member,), {"voice": None, "bot": False}))
    member._user = SimpleNamespace(id=id(member))
    return member


async def test_changes_station_and_turns_off() -> None:
    world = World()
    channel = world.channel(person())
    first = await world.cog._start(channel, STATION)
    second = await world.cog._start(channel, OTHER)
    await asyncio.sleep(0.01)  # the end of the first one must not end the second
    assert world.cog.sessions == {1: second} and world.cog.radio.live == [OTHER.key]
    assert first.voice is second.voice

    await world.cog.end(second)
    assert not world.cog.sessions and not world.cog.radio.live and world.guild.voice_client is None


async def test_only_moves_if_nobody_listens() -> None:
    world = World()
    listener = person()
    busy, asking = world.channel(listener), world.channel(person())
    await world.cog._start(busy, STATION)
    with pytest.raises(RefusedError) as refused:
        await world.cog._start(asking, OTHER)
    assert refused.value.key == "radio.in_use"
    busy.members.remove(listener)
    session = await world.cog._start(asking, OTHER)
    assert session.voice.channel is asking
    await world.cog.cog_unload()


async def test_leaves_empty_channels(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cog_module, "ALONE_FOR", 0.03)
    world = World()
    listener = person()
    channel = world.channel(listener)
    session: Session = await world.cog._start(channel, STATION)
    channel.members.remove(listener)
    world.cog._watch(session)
    channel.members.append(listener)
    world.cog._watch(session)  # back in time
    await asyncio.sleep(0.06)
    assert world.cog.sessions
    channel.members.remove(listener)
    world.cog._watch(session)
    await asyncio.sleep(0.06)
    assert not world.cog.sessions and world.guild.voice_client is None


async def test_ends_when_the_connection_does() -> None:
    world = World()
    session = await world.cog._start(world.channel(person()), STATION)
    session.voice.stop()  # what discord.py does when someone disconnects her
    await asyncio.sleep(0.01)
    assert not world.cog.sessions and not world.cog.radio.live


async def test_does_not_join_when_it_cannot_play() -> None:
    world = World(down=True)
    with pytest.raises(ExternalUnavailableError):
        await world.cog._start(world.channel(person()), STATION)
    assert world.guild.voice_client is None and not world.cog.sessions

    world = World(max_servers=0)
    with pytest.raises(RefusedError) as refused:
        await world.cog._start(world.channel(person()), STATION)
    assert refused.value.key == "radio.busy" and not world.stations.streams


def test_where_it_can_play() -> None:
    world = World()

    def refusal(member: Any) -> str:
        with pytest.raises(RefusedError) as refused:
            voice_channel_for(member)
        return refused.value.key

    member = person()
    assert refusal(member) == "radio.join_first"
    member.voice = SimpleNamespace(channel=object.__new__(discord.StageChannel))
    assert refusal(member) == "radio.no_stages"
    world.channel(member, speak=False)
    assert refusal(member) == "radio.not_allowed"
    world.channel(member, limit=1)
    assert refusal(member) == "radio.channel_full"
    channel = world.channel(member, limit=2)
    assert voice_channel_for(member) is channel
