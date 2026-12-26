"""The AbbyBot Discord client."""

import asyncio
import logging
from collections.abc import Mapping

import discord
import httpx
from discord import app_commands
from discord.ext import commands
from redis.asyncio import Redis
from sqlalchemy import text

from abbybot_bot.config import BotSettings
from abbybot_bot.heartbeat import Heartbeat
from abbybot_bot.ui.context import AbbyInteraction
from abbybot_bot.ui.errors import NotParticipatingError, handle_command_error
from abbybot_bot.ui.translator import AbbyTranslator
from abbybot_core.cache import MemoryCache
from abbybot_core.db import Database
from abbybot_core.deliveries import Deliveries, RedisDeliveries
from abbybot_core.external import ExternalApi
from abbybot_core.queue import ArqQueue
from abbybot_core.services import Services
from abbybot_core.signals import RedisGuildSignals
from abbybot_core.status import RedisStatusBoard
from abbybot_core.storage import S3Storage

log = logging.getLogger(__name__)

# Loaded in this order by setup_hook.
EXTENSIONS = (
    "abbybot_bot.cogs.guild_sync",
    "abbybot_bot.cogs.general",
    "abbybot_bot.cogs.fun",
    "abbybot_bot.cogs.anime",
    "abbybot_bot.cogs.pictures",
    "abbybot_bot.cogs.weather",
    "abbybot_bot.cogs.privacy",
    "abbybot_bot.cogs.events",
    "abbybot_bot.cogs.greetings",
    "abbybot_bot.cogs.logs",
    "abbybot_bot.cogs.samples",
    "abbybot_bot.cogs.owner",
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
    intents.moderation = True  # audit log entries: bans, kicks, server changes
    intents.voice_states = True  # voice logs
    return intents


# Commands that still work for users who opted out (so they can see help and opt back in).
OPT_OUT_ALLOWED_COMMANDS = frozenset({"privacy", "help"})


# Any command, per user. Commands that cost more add their own limit on top.
COMMANDS_PER_USER = app_commands.Cooldown(5, 10.0)


class AbbyCommandTree(app_commands.CommandTree["AbbyBot"]):
    def __init__(self, client: "AbbyBot") -> None:
        super().__init__(client)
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


class AbbyBot(commands.AutoShardedBot):
    """Sharded from day one: Discord requires sharding past 2,500 guilds."""

    database: Database
    services: Services
    storage: S3Storage | None = None
    queue: ArqQueue | None = None
    signals_task: asyncio.Task[None] | None = None

    def __init__(self, settings: BotSettings) -> None:
        super().__init__(
            # Slash commands only. Text commands are reserved for the owner, via mention.
            command_prefix=commands.when_mentioned,
            help_command=None,
            intents=build_intents(),
            tree_cls=AbbyCommandTree,
            allowed_mentions=discord.AllowedMentions(everyone=False, roles=False),
            activity=discord.Activity(type=discord.ActivityType.watching, name="Bocchi the Rock!"),
        )
        self.settings = settings
        self.cache = MemoryCache()
        # Connects when first used. Short timeouts: results are recorded while handling events.
        self._redis = Redis.from_url(settings.redis_url, socket_timeout=1, socket_connect_timeout=1)
        self.deliveries: Deliveries = RedisDeliveries(self._redis)
        self.heartbeat = Heartbeat(self, RedisStatusBoard(self._redis))
        self._external_http = httpx.AsyncClient()
        self._external_cache = MemoryCache(max_entries=2_000)

    async def setup_hook(self) -> None:
        """Runs once per process, before connecting to the gateway (unlike ``on_ready``)."""
        self.database = Database.connect(
            self.settings.database_url, echo=self.settings.database_echo
        )
        async with self.database.engine.connect() as connection:
            await connection.execute(text("SELECT 1"))  # fail fast if the database is down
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

        await self.sync_commands_on_startup()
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
                    async for guild_id in RedisGuildSignals(redis).listen():
                        if guild_id is None:  # (re)connected: changes may have been missed
                            await self.cache.clear()
                            log.info("Listening for dashboard changes")
                        else:
                            await self.services.guilds.forget(guild_id)
            except Exception as error:
                log.warning("Not listening for dashboard changes (%s), retrying", error)
            await asyncio.sleep(SIGNALS_RETRY_DELAY)

    async def sync_commands_on_startup(self) -> None:
        """Sync slash commands if configured. A failed sync is logged, never fatal."""
        try:
            if self.settings.dev_guild_id is not None:
                guild = discord.Object(id=self.settings.dev_guild_id)
                self.tree.copy_global_to(guild=guild)
                synced = await self.tree.sync(guild=guild)
                log.info("Synced %d commands to dev guild %s", len(synced), guild.id)
            elif self.settings.sync_commands:
                synced = await self.tree.sync()
                log.info("Synced %d commands globally", len(synced))
        except discord.Forbidden:
            log.error(
                "Could not sync commands to DEV_GUILD_ID=%s (403 Missing Access). Check that it "
                "is a server ID (not a channel ID), that AbbyBot is in that server, and that it "
                "was invited with the 'applications.commands' scope.",
                self.settings.dev_guild_id,
            )
        except discord.HTTPException:
            log.exception("Could not sync slash commands")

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
        await self._redis.aclose()
        if self.queue is not None:
            await self.queue.close()
        if self.storage is not None:
            await self.storage.close()
        if hasattr(self, "database"):
            await self.database.dispose()
            log.info("Database connections closed")
