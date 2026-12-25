"""Guild registration and per-guild settings (language, reactions, event modules)."""

from collections.abc import Iterable
from dataclasses import dataclass, field

from pydantic import BaseModel

from abbybot_core.cache import Cache
from abbybot_core.db import Database
from abbybot_core.errors import GuildNotRegisteredError
from abbybot_core.guild_config import GuildConfig
from abbybot_core.i18n import Locale
from abbybot_core.repositories import GuildInfo, GuildRepository
from abbybot_core.repositories.guilds import SettingsRow
from abbybot_core.signals import GuildSignals


@dataclass(frozen=True, slots=True)
class GuildSettings:
    guild_id: int
    locale: Locale
    events_enabled: bool  # AbbyBot's own reactions: mentions and deleted messages
    config: GuildConfig = field(default_factory=GuildConfig)

    @classmethod
    def from_row(cls, row: SettingsRow) -> "GuildSettings":
        return cls(
            guild_id=row.id,
            locale=Locale.parse(row.locale),
            events_enabled=row.events_enabled,
            config=GuildConfig.parse(row.settings),
        )


class GuildService:
    SETTINGS_TTL = 300.0

    def __init__(
        self, database: Database, cache: Cache, signals: GuildSignals | None = None
    ) -> None:
        self._database = database
        self._cache = cache
        self._signals = signals

    @staticmethod
    def _cache_key(guild_id: int) -> str:
        return f"guild:{guild_id}:settings"

    async def _remember(self, settings: GuildSettings) -> GuildSettings:
        await self._cache.set(self._cache_key(settings.guild_id), settings, ttl=self.SETTINGS_TTL)
        return settings

    async def get_settings(self, guild_id: int) -> GuildSettings | None:
        """Settings of an active guild (cached), or ``None`` if it is not registered."""
        cached = await self._cache.get(self._cache_key(guild_id))
        if isinstance(cached, GuildSettings):
            return cached
        async with self._database.session() as session:
            row = await GuildRepository(session).get_settings(guild_id)
        return None if row is None else await self._remember(GuildSettings.from_row(row))

    async def register(self, info: GuildInfo) -> GuildSettings:
        """Register a guild, or refresh its data. Existing settings are kept."""
        async with self._database.session() as session:
            row = await GuildRepository(session).upsert(info)
        return await self._remember(GuildSettings.from_row(row))

    async def get_or_register(self, info: GuildInfo) -> GuildSettings:
        return await self.get_settings(info.id) or await self.register(info)

    async def mark_left(self, guild_id: int) -> None:
        async with self._database.session() as session:
            await GuildRepository(session).mark_left(guild_id)
        await self._cache.delete(self._cache_key(guild_id))

    async def active_ids(self, guild_ids: Iterable[int]) -> set[int]:
        """Which of these guilds AbbyBot is currently in."""
        async with self._database.session() as session:
            return await GuildRepository(session).active_ids(guild_ids)

    async def forget(self, guild_id: int) -> None:
        """Drop the cached settings, because another process changed them."""
        await self._cache.delete(self._cache_key(guild_id))

    async def update(
        self,
        guild_id: int,
        *,
        locale: Locale | None = None,
        events_enabled: bool | None = None,
        modules: dict[str, BaseModel] | None = None,
    ) -> GuildSettings:
        """Change only what is given. ``modules`` maps :class:`GuildConfig` fields to values."""
        unknown = set(modules or {}) - set(GuildConfig.model_fields)
        if unknown:
            raise ValueError(f"Unknown modules: {sorted(unknown)}")
        columns: dict[str, object] = {}
        if locale is not None:
            columns["locale"] = locale.value
        if events_enabled is not None:
            columns["events_enabled"] = events_enabled
        documents = {name: m.model_dump(mode="json") for name, m in (modules or {}).items()}

        async with self._database.session() as session:
            row = await GuildRepository(session).update_settings(
                guild_id, modules=documents, **columns
            )
        if row is None:
            await self.forget(guild_id)
            raise GuildNotRegisteredError(guild_id)
        settings = await self._remember(GuildSettings.from_row(row))
        if self._signals is not None:
            await self._signals.guild_changed(guild_id)
        return settings
