"""/radio: AbbyBot joins a voice channel and plays a station."""

import asyncio
import contextlib
import logging
import shutil
from dataclasses import dataclass
from typing import Any
from weakref import WeakValueDictionary

import discord
from discord import app_commands
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.radio import STATIONS, Radio, Station
from abbybot_bot.ui import AbbyInteraction, command_description, resolve_locale
from abbybot_bot.ui.checks import outside_data_cooldown
from abbybot_bot.ui.embeds import abby_embed
from abbybot_bot.ui.errors import RefusedError
from abbybot_bot.ui.translator import translated_text
from abbybot_core.errors import ExternalUnavailableError
from abbybot_core.i18n import Locale, t

log = logging.getLogger(__name__)

STATION_TIMEOUT = 15.0
VOICE_TIMEOUT = 20.0
# How long AbbyBot stays in a channel without people, in seconds.
ALONE_FOR = 120.0

STATION_CHOICES = [
    app_commands.Choice(name=f"{station.name} ({station.genre})", value=station.key)
    for station in STATIONS.values()
]


@dataclass(eq=False, slots=True)
class Session:
    """AbbyBot playing in a server."""

    guild: discord.Guild
    station: Station
    voice: discord.VoiceClient
    alone: asyncio.Task[None] | None = None

    def people(self) -> list[discord.Member]:
        """Who is with her, without bots."""
        # Not ``voice.channel``: it is updated later than the events when someone moves her.
        state = self.guild.me.voice
        channel = state.channel if state else None
        return [member for member in channel.members if not member.bot] if channel else []


def station_embed(title: str, session: Session, locale: Locale) -> discord.Embed:
    station = session.station
    embed = abby_embed(title, f"📻 **[{station.name}]({station.website})**")
    embed.add_field(name=t("radio.genre", locale), value=station.genre)
    embed.add_field(name=t("radio.channel", locale), value=session.voice.channel.mention)
    return embed


def voice_channel_for(member: discord.Member | discord.User) -> discord.VoiceChannel:
    """The voice channel of whoever asks, if AbbyBot can play there."""
    state = member.voice if isinstance(member, discord.Member) else None
    channel = state.channel if state else None
    if channel is None:
        raise RefusedError("radio.join_first")
    if not isinstance(channel, discord.VoiceChannel):
        raise RefusedError("radio.no_stages")
    me = channel.guild.me
    allowed = channel.permissions_for(me)
    if not (allowed.view_channel and allowed.connect and allowed.speak):
        raise RefusedError("radio.not_allowed", channel=channel.mention)
    full = channel.user_limit and len(channel.members) >= channel.user_limit
    if full and me not in channel.members and not allowed.move_members:
        raise RefusedError("radio.channel_full", channel=channel.mention)
    return channel


class RadioCog(
    commands.GroupCog,
    name="Radio",
    group_name="radio",
    group_description=command_description("Listen to the radio in a voice channel.", "radio"),
):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot
        self.radio = Radio()
        self.sessions: dict[int, Session] = {}
        self._locks: WeakValueDictionary[int, asyncio.Lock] = WeakValueDictionary()
        self._tasks: set[asyncio.Task[None]] = set()
        super().__init__()

    async def cog_load(self) -> None:
        if shutil.which("ffmpeg") is None:
            log.warning("ffmpeg is not installed: /radio will not play anything")

    async def cog_unload(self) -> None:
        await asyncio.gather(
            *(self.end(session) for session in list(self.sessions.values())),
            return_exceptions=True,
        )
        self.radio.close()

    def _lock(self, guild_id: int) -> asyncio.Lock:
        return self._locks.setdefault(guild_id, asyncio.Lock())

    # --- commands --------------------------------------------------------------------------------

    @app_commands.command(
        name="play",
        description=command_description("Play a station in your voice channel.", "radio_play"),
    )
    @app_commands.describe(station=translated_text("Which station", "params.station"))
    @app_commands.choices(station=STATION_CHOICES)
    @outside_data_cooldown()
    async def play(self, interaction: AbbyInteraction, station: app_commands.Choice[str]) -> None:
        locale = await resolve_locale(interaction)
        channel = voice_channel_for(interaction.user)
        if shutil.which("ffmpeg") is None:
            raise RefusedError("radio.unavailable")
        await interaction.response.defer()
        async with self._lock(channel.guild.id):
            session = await self._start(channel, STATIONS[station.value])
        await interaction.followup.send(
            embed=station_embed(t("radio.playing", locale), session, locale)
        )

    @app_commands.command(
        name="stop", description=command_description("Turn the radio off.", "radio_stop")
    )
    async def stop(self, interaction: AbbyInteraction) -> None:
        locale = await resolve_locale(interaction)
        session = self._current(interaction)
        people = session.people()
        if people and interaction.user not in people:
            raise RefusedError("radio.in_use", channel=session.voice.channel.mention)
        await interaction.response.defer()
        await self.end(session)
        await interaction.followup.send(t("radio.stopped", locale))

    @app_commands.command(
        name="now", description=command_description("See what is playing.", "radio_now")
    )
    async def now(self, interaction: AbbyInteraction) -> None:
        locale = await resolve_locale(interaction)
        session = self._current(interaction)
        await interaction.response.send_message(
            embed=station_embed(t("radio.now", locale), session, locale), ephemeral=True
        )

    def _current(self, interaction: AbbyInteraction) -> Session:
        session = self.sessions.get(interaction.guild_id or 0)
        if session is None:
            raise RefusedError("radio.nothing")
        return session

    # --- playing ---------------------------------------------------------------------------------

    async def _start(self, channel: discord.VoiceChannel, station: Station) -> Session:
        guild = channel.guild
        current = self.sessions.get(guild.id)
        if current is None and len(self.sessions) >= self.bot.settings.radio_max_servers:
            raise RefusedError("radio.busy")
        if current is not None and guild.me not in channel.members and current.people():
            raise RefusedError("radio.in_use", channel=current.voice.channel.mention)

        listener = self.radio.listen(station)
        try:
            if not await asyncio.to_thread(listener.wait_for_audio, STATION_TIMEOUT):
                raise ExternalUnavailableError(station.name)
            voice = await self._connect(channel)
            voice.stop()  # the previous station
            session = Session(guild, station, voice)
            loop = asyncio.get_running_loop()

            def finished(error: Exception | None) -> None:
                """In the thread of the player: the station or the voice connection ended."""
                if error is not None:
                    log.warning("The radio stopped in guild %s: %s", guild.id, error)
                with contextlib.suppress(RuntimeError):  # AbbyBot is already off
                    loop.call_soon_threadsafe(self._end_soon, session)

            voice.play(listener, after=finished)
        except BaseException:
            listener.cleanup()
            raise
        if current is not None and current.alone is not None:
            current.alone.cancel()
        self.sessions[guild.id] = session
        self._watch(session)  # they may have left while she was connecting
        return session

    async def _connect(self, channel: discord.VoiceChannel) -> discord.VoiceClient:
        voice: Any = channel.guild.voice_client
        try:
            if voice is not None and voice.is_connected():
                await voice.move_to(channel, timeout=VOICE_TIMEOUT)
                if voice.is_connected():
                    return voice  # type: ignore[no-any-return]
            if voice is not None:
                await voice.disconnect(force=True)
            return await channel.connect(timeout=VOICE_TIMEOUT, self_deaf=True)
        except (TimeoutError, discord.DiscordException) as error:
            log.warning("Could not join a voice channel in guild %s: %r", channel.guild.id, error)
            raise RefusedError("radio.cannot_connect", channel=channel.mention) from error

    async def end(self, session: Session) -> None:
        """Leave the channel, unless something else is playing there by now."""
        async with self._lock(session.guild.id):
            if self.sessions.get(session.guild.id) is not session:
                return
            del self.sessions[session.guild.id]
            if session.alone is not None and session.alone is not asyncio.current_task():
                session.alone.cancel()
            await session.voice.disconnect(force=True)

    def _end_soon(self, session: Session) -> None:
        task = asyncio.create_task(self.end(session))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    # --- leaving empty channels ------------------------------------------------------------------

    @commands.Cog.listener()
    async def on_voice_state_update(
        self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState
    ) -> None:
        session = self.sessions.get(member.guild.id)
        if session is not None and before.channel != after.channel:
            self._watch(session)

    @commands.Cog.listener()
    async def on_guild_remove(self, guild: discord.Guild) -> None:
        session = self.sessions.get(guild.id)
        if session is not None:
            await self.end(session)

    def _watch(self, session: Session) -> None:
        if session.people():
            if session.alone is not None:
                session.alone.cancel()
                session.alone = None
        elif session.alone is None:
            session.alone = asyncio.create_task(self._leave_if_alone(session))

    async def _leave_if_alone(self, session: Session) -> None:
        await asyncio.sleep(ALONE_FOR)
        await self.end(session)


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(RadioCog(bot))
