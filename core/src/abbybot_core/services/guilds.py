"""Guild registration and per-guild settings (language, events toggle)."""

from dataclasses import dataclass

from abbybot_core.cache import Cache
from abbybot_core.db import Database
from abbybot_core.errors import GuildNotRegisteredError
from abbybot_core.i18n import Locale
from abbybot_core.repositories import GuildInfo, GuildRepository
from abbybot_core.repositories.guilds import SettingsRow


@dataclass(frozen=True, slots=True)
class GuildSettings:
    guild_id: int
    locale: Locale
    events_enabled: bool

    @classmethod
    def from_row(cls, row: SettingsRow) -> "GuildSettings":
        return cls(
            guild_id=row.id, locale=Locale.parse(row.locale), events_enabled=row.events_enabled
        )


class GuildService:
    SETTINGS_TTL = 300.0

    def __init__(self, database: Database, cache: Cache) -> None:
        self._database = database
        self._cache = cache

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

    async def set_locale(self, guild_id: int, locale: Locale) -> GuildSettings:
        return await self._update(guild_id, locale=locale.value)

    async def set_events_enabled(self, guild_id: int, enabled: bool) -> GuildSettings:
        return await self._update(guild_id, events_enabled=enabled)

    async def _update(self, guild_id: int, **values: object) -> GuildSettings:
        async with self._database.session() as session:
            row = await GuildRepository(session).update_settings(guild_id, **values)
        if row is None:
            await self._cache.delete(self._cache_key(guild_id))
            raise GuildNotRegisteredError(guild_id)
        return await self._remember(GuildSettings.from_row(row))
