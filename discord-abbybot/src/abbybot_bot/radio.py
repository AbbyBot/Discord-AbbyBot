"""Radio stations, and the audio behind /radio.

Each station is downloaded and encoded once, however many servers listen to it: a
:class:`Broadcast` reads it in its own thread and hands every packet to its :class:`Listener`\\ s.
discord.py reads each listener from another thread, one packet every 20 ms.
"""

import logging
import subprocess
import threading
from collections import deque
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Protocol

import discord
from discord.oggparse import OggStream
from discord.opus import OPUS_SILENCE

log = logging.getLogger(__name__)

PACKETS_PER_SECOND = 50
# Audio kept before starting to play, so that small network delays are not heard.
CUSHION = PACKETS_PER_SECOND
# Stations send a few seconds at once when connecting. Older audio is dropped past this.
MAX_BUFFER = 30 * PACKETS_PER_SECOND
BITRATE = "96k"
STALLED_AFTER = 15  # seconds without data
ATTEMPTS = 5  # in a row without any audio, before giving up on a station
MAX_RETRY_DELAY = 10.0


@dataclass(frozen=True, slots=True)
class Station:
    key: str
    name: str
    genre: str
    url: str
    website: str


# Only stations that accept being played by Discord bots: a public stream is not a permission.
# Never play addresses written by users, they could point to our own network.
STATIONS = {
    station.key: station
    for station in (
        # They list the Discord bots that play them: https://listen.moe/apps
        Station(
            "listen-moe-jpop",
            "LISTEN.moe J-pop",
            "J-pop, anime",
            "https://listen.moe/fallback",
            "https://listen.moe",
        ),
        Station(
            "listen-moe-kpop",
            "LISTEN.moe K-pop",
            "K-pop",
            "https://listen.moe/kpop/fallback",
            "https://listen.moe/kpop",
        ),
    )
}


class Stream(Protocol):
    """One connection to a station."""

    def packets(self) -> Iterator[bytes]:
        """Opus packets of 20 ms. Ends when the connection does."""

    def close(self) -> None:
        """End it. May be called from another thread, and more than once."""


class FFmpegStream:
    def __init__(self, station: Station) -> None:
        self._process = subprocess.Popen(
            [
                *("ffmpeg", "-nostdin", "-loglevel", "error"),
                *("-rw_timeout", str(STALLED_AFTER * 1_000_000), "-user_agent", "AbbyBot"),
                *("-i", station.url, "-map", "0:a:0", "-map_metadata", "-1"),
                *("-c:a", "libopus", "-ar", "48000", "-ac", "2", "-b:a", BITRATE),
                # Small pages: by default ffmpeg hands over one whole second at a time.
                *("-f", "opus", "-page_duration", "100000", "pipe:1"),
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
        )

    def packets(self) -> Iterator[bytes]:
        assert self._process.stdout is not None
        with self._process:  # closes the pipe and waits for the process
            try:
                for packet in OggStream(self._process.stdout).iter_packets():
                    if not packet.startswith((b"OpusHead", b"OpusTags")):
                        yield packet
            finally:
                self.close()

    def close(self) -> None:
        self._process.kill()


class Listener(discord.AudioSource):
    """A station, as heard in one server."""

    def __init__(self, broadcast: "Broadcast") -> None:
        self._broadcast = broadcast
        self._buffer: deque[bytes] = deque(maxlen=MAX_BUFFER)
        self._filling = True

    def feed(self, packet: bytes) -> None:
        self._buffer.append(packet)

    def wait_for_audio(self, timeout: float) -> bool:
        """Block until the station sounds. ``False``: it does not."""
        return self._broadcast.started.wait(timeout) and not self._broadcast.ended

    def is_opus(self) -> bool:
        return True

    def read(self) -> bytes:
        if self._filling and (len(self._buffer) >= CUSHION or self._broadcast.ended):
            self._filling = False
        if self._buffer and not self._filling:
            return self._buffer.popleft()
        if self._broadcast.ended:
            return b""  # nothing else to play
        self._filling = True
        return OPUS_SILENCE

    def cleanup(self) -> None:
        self._broadcast.leave(self)


class Broadcast:
    """A station while someone listens to it."""

    def __init__(self, station: Station, radio: "Radio") -> None:
        self.station = station
        self.started = threading.Event()  # it sounded, or it ended without ever doing so
        self.ended = False
        self.listeners: set[Listener] = set()
        self._radio = radio
        self._stop = threading.Event()
        self._stream: Stream | None = None

    def start(self) -> None:
        name = f"radio-{self.station.key}"
        threading.Thread(target=self._run, name=name, daemon=True).start()

    def leave(self, listener: Listener) -> None:
        with self._radio.lock:
            self.listeners.discard(listener)
            if not self.listeners:
                self.stop()

    def stop(self) -> None:
        with self._radio.lock:
            self._radio.forget(self)
            self._stop.set()
            if self._stream is not None:
                self._stream.close()

    def _run(self) -> None:
        failures = 0
        try:
            while not self._stop.is_set():
                failures = 0 if self._play_once() else failures + 1
                if self._stop.is_set():
                    break
                if failures >= ATTEMPTS:
                    log.warning("Giving up on the station %s", self.station.key)
                    break
                log.info("Lost the station %s, connecting again", self.station.key)
                self._stop.wait(min(2.0**failures, MAX_RETRY_DELAY))
        except Exception:
            log.exception("The station %s failed", self.station.key)
        finally:
            with self._radio.lock:
                self._radio.forget(self)
                self.ended = True
            self.started.set()

    def _play_once(self) -> bool:
        """Play until the connection ends. Whether there was any audio."""
        with self._radio.lock:
            if self._stop.is_set():
                return False
            self._stream = stream = self._radio.connect(self.station)
        sounded = False
        for packet in stream.packets():
            with self._radio.lock:
                listeners = tuple(self.listeners)
            for listener in listeners:
                listener.feed(packet)
            if not sounded:
                sounded = True
                self.started.set()
        return sounded


class Radio:
    """The stations playing right now."""

    def __init__(self, connect: Callable[[Station], Stream] = FFmpegStream) -> None:
        self.connect = connect
        # Reentrant: discord.py also cleans a listener up when Python discards it.
        self.lock = threading.RLock()
        self._live: dict[str, Broadcast] = {}

    @property
    def live(self) -> list[str]:
        with self.lock:
            return list(self._live)

    def listen(self, station: Station) -> Listener:
        """Call ``cleanup`` on the result when done: the last one to leave turns it off."""
        with self.lock:
            broadcast = self._live.get(station.key)
            if broadcast is None:
                broadcast = self._live[station.key] = Broadcast(station, self)
                broadcast.start()
            listener = Listener(broadcast)
            broadcast.listeners.add(listener)
            return listener

    def forget(self, broadcast: Broadcast) -> None:
        with self.lock:
            if self._live.get(broadcast.station.key) is broadcast:
                del self._live[broadcast.station.key]

    def close(self) -> None:
        with self.lock:
            for broadcast in list(self._live.values()):
                broadcast.stop()
