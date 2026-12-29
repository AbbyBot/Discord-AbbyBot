"""The AbbyBot Discord client."""

import asyncio
import logging
from collections.abc import Mapping
from typing import Any

import discord
import httpx
from discord import app_commands
from discord.ext import commands
from redis.asyncio import Redis
from sqlalchemy import text

from abbybot_bot.commands_sync import publish_if_changed
from abbybot_bot.config import BotSettings
from abbybot_bot.heartbeat import Heartbeat
from abbybot_bot.ui.context import AbbyInteraction
from abbybot_bot.ui.errors import NotParticipatingError, classify, handle_command_error
from abbybot_bot.ui.translator import AbbyTranslator
from abbybot_core.cache import MemoryCache
from abbybot_core.db import Database
from abbybot_core.deliveries import Deliveries, RedisDeliveries
from abbybot_core.external import ExternalApi
from abbybot_core.queue import ArqQueue
from abbybot_core.services import Outcome, Services
from abbybot_core.signals import RedisSignals
from abbybot_core.status import RedisStatusBoard
from abbybot_core.storage import S3Storage
from abbybot_core.telemetry import Telemetry

log = logging.getLogger(__name__)

# Loaded in this order by setup_hook.
EXTENSIONS = (
    "abbybot_bot.cogs.guild_sync",
    "abbybot_bot.cogs.general",
    "abbybot_bot.cogs.language",
    "abbybot_bot.cogs.fun",
    "abbybot_bot.cogs.anime",
    "abbybot_bot.cogs.pictures",
    "abbybot_bot.cogs.weather",
    "abbybot_bot.cogs.radio",
    "abbybot_bot.cogs.privacy",
    "abbybot_bot.cogs.events",
    "abbybot_bot.cogs.direct_messages",
    "abbybot_bot.cogs.greetings",
    "abbybot_bot.cogs.moderation",
    "abbybot_bot.cogs.birthdays",
    "abbybot_bot.cogs.logs",
    "abbybot_bot.cogs.samples",
    "abbybot_bot.cogs.departures",
    "abbybot_bot.cogs.owner",
    "abbybot_bot.cogs.presence",
)
# Loaded only when object storage and the job queue are reachable.
IMAGE_EXTENSION = "abbybot_bot.cogs.images"
# Wait between attempts to reconnect to Redis, in seconds.
SIGNALS_RETRY_DELAY = 15.0


def build_intents() -> discord.Intents:
    """Only what AbbyBot uses. ``members`` is privileged: enable it in the Developer Portal."""
    intents = discord.Intents.none()
    intents.guilds = True
    intents.members = True  # member sync, joins and leaves
    intents.guild_messages = True  # mentions, deleted-message reactions, message logs
    intents.dm_messages = True  # to explain that AbbyBot only works in servers
    intents.moderation = True  # audit log entries: bans, kicks, server changes
    intents.voice_states = True  # voice logs, radio
    return intents


# Commands that still work for users who opted out (so they can see help and opt back in).
OPT_OUT_ALLOWED_COMMANDS = frozenset({"privacy", "help"})


# Any command, per user. Commands that cost more add their own limit on top.
COMMANDS_PER_USER = app_commands.Cooldown(5, 10.0)


class AbbyCommandTree(app_commands.CommandTree["AbbyBot"]):
    def __init__(self, client: "AbbyBot") -> None:
        # Discord does not offer the commands in private messages. /privacy says otherwise, for
        # people who no longer share a server with AbbyBot.
        super().__init__(
            client,
            allowed_contexts=app_commands.AppCommandContext(
                guild=True, dm_channel=False, private_channel=False
            ),
        )
        self._usage: commands.CooldownMapping[AbbyInteraction] = (
            commands.CooldownMapping.from_cooldown(
                COMMANDS_PER_USER.rate, COMMANDS_PER_USER.per, lambda i: i.user.id
            )
        )

    async def interaction_check(self, interaction: AbbyInteraction) -> bool:
        """Runs before every slash command: users who opted out get no effect."""
        # Autocomplete also passes through here, once per keystroke.
        if interaction.type is discord.InteractionType.application_command:
            wait = self._usage.update_rate_limit(interaction)
            if wait:
                raise app_commands.CommandOnCooldown(COMMANDS_PER_USER, wait)
        command = interaction.command
        root = getattr(command, "root_parent", None) or command
        if root is not None and root.name in OPT_OUT_ALLOWED_COMMANDS:
            return True
        if not await interaction.client.services.users.participates(interaction.user.id):
            raise NotParticipatingError
        return True

    async def on_error(
        self, interaction: AbbyInteraction, error: app_commands.AppCommandError
    ) -> None:
        await handle_command_error(interaction, error)
        # People who opted out are not counted either.
        if (
            interaction.type is discord.InteractionType.application_command
            and interaction.command is not None
            and not isinstance(error, NotParticipatingError)
        ):
            outcome = Outcome.REFUSED if classify(error).expected else Outcome.FAILED
            interaction.client.count_use(interaction.command.qualified_name, outcome)


class AbbyBot(commands.AutoShardedBot):
    """Sharded from day one: Discord requires sharding past 2,500 guilds."""

    database: Database
    services: Services
    storage: S3Storage | None = None
    queue: ArqQueue | None = None
    signals_task: asyncio.Task[None] | None = None
    telemetry: Telemetry | None = None

    def __init__(self, settings: BotSettings) -> None:
        super().__init__(
            # Slash commands only. Text commands are reserved for the owner, via mention.
            command_prefix=commands.when_mentioned,
            help_command=None,
            intents=build_intents(),
            tree_cls=AbbyCommandTree,
            allowed_mentions=discord.AllowedMentions(everyone=False, roles=False),
        )
        self.settings = settings
        self.cache = MemoryCache()
        # Connects when first used. Short timeouts: results are recorded while handling events.
        self.redis = Redis.from_url(settings.redis_url, socket_timeout=1, socket_connect_timeout=1)
        self.deliveries: Deliveries = RedisDeliveries(self.redis)
        self.heartbeat = Heartbeat(self, RedisStatusBoard(self.redis))
        self._external_http = httpx.AsyncClient()
        self._external_cache = MemoryCache(max_entries=2_000)

    async def setup_hook(self) -> None:
        """Runs once per process, before connecting to the gateway (unlike ``on_ready``)."""
        self.database = Database.connect(
            self.settings.database_url, echo=self.settings.database_echo
        )
        async with self.database.engine.connect() as connection:
            await connection.execute(text("SELECT 1"))  # fail fast if the database is down
        self.telemetry = Telemetry(self.database, "bot")
        self.telemetry.start()
        await self.connect_image_backends()
        self.services = Services.build(
            self.database, self.cache, storage=self.storage, queue=self.queue
        )
        self.signals_task = asyncio.create_task(self.watch_guild_changes())

        await self.tree.set_translator(AbbyTranslator())
        extensions = [*EXTENSIONS, IMAGE_EXTENSION] if self.services.images else list(EXTENSIONS)
        for extension in extensions:
            await self.load_extension(extension)
        log.info("Loaded %d extensions", len(extensions))

        await publish_if_changed(self.tree, self.redis)
        await self.heartbeat.check_last_stop()
        self.heartbeat.start()

    def external_api(
        self, name: str, base_url: str, *, headers: Mapping[str, str] | None = None
    ) -> ExternalApi:
        """A client for a third-party API. Create it once per cog, not per command use."""
        return ExternalApi(
            self._external_http, self._external_cache, name=name, base_url=base_url, headers=headers
        )

    async def connect_image_backends(self) -> None:
        """Object storage + job queue for image commands. Optional: the bot runs without them."""
        storage = S3Storage.from_settings(self.settings)
        try:
            await storage.open()
            await storage.ensure_bucket()
            queue = await ArqQueue.connect(self.settings.redis_url)
        except Exception as error:
            await storage.close()
            log.warning("Image commands disabled: storage or queue unavailable (%s)", error)
            return
        self.storage, self.queue = storage, queue

    async def watch_guild_changes(self) -> None:
        """Apply dashboard changes immediately, by dropping the cached settings they affect.

        Without Redis the bot keeps working: changes then apply when the cache expires.
        """
        while True:
            try:
                async with Redis.from_url(self.settings.redis_url) as redis:
                    async for change in RedisSignals(redis).listen():
                        if change is None:  # (re)connected: changes may have been missed
                            await self.cache.clear()
                            log.info("Listening for dashboard changes")
                        elif change[0] == "guild":
                            await self.services.guilds.forget(change[1])
                        else:
                            await self.services.users.forget(change[1])
            except Exception as error:
                log.warning("Not listening for dashboard changes (%s), retrying", error)
            await asyncio.sleep(SIGNALS_RETRY_DELAY)

    def count_use(self, command: str, outcome: Outcome) -> None:
        if self.telemetry is not None:
            self.telemetry.count(command, outcome)

    async def on_app_command_completion(self, _: AbbyInteraction, command: Any) -> None:
        self.count_use(command.qualified_name, Outcome.DONE)

    async def on_error(self, event_method: str, /, *args: Any, **kwargs: Any) -> None:
        """An event listener failed."""
        subject = args[0] if args else None
        guild = subject if isinstance(subject, discord.Guild) else getattr(subject, "guild", None)
        guild_id = getattr(guild, "id", None) or getattr(subject, "guild_id", None)
        log.exception(
            "Event %s failed",
            event_method,
            extra={"place": event_method, "guild_id": guild_id},
        )

    async def on_ready(self) -> None:
        # May fire several times (reconnects): never do one-time setup here.
        assert self.user is not None
        log.info("Ready as %s (%s) in %d guilds", self.user, self.user.id, len(self.guilds))

    async def close(self) -> None:
        await self.heartbeat.stop()
        if self.signals_task is not None:
            self.signals_task.cancel()
        await super().close()
        await self._external_http.aclose()
        await self.redis.aclose()
        if self.queue is not None:
            await self.queue.close()
        if self.storage is not None:
            await self.storage.close()
        if self.telemetry is not None:
            await self.telemetry.stop()
        if hasattr(self, "database"):
            await self.database.dispose()
            log.info("Database connections closed")
