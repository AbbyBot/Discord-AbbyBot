"""Anime and manga: /anime, /manga and /character, with data from AniList."""

import discord
from discord import app_commands
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.ui import AbbyInteraction, command_description, resolve_locale
from abbybot_bot.ui.checks import outside_data_cooldown
from abbybot_bot.ui.embeds import abby_embed
from abbybot_bot.ui.translator import translated_text
from abbybot_bot.ui.views import ResultsView
from abbybot_core.i18n import Locale, messages, t
from abbybot_core.sources import anilist
from abbybot_core.sources.anilist import AniList, Character, Media, MediaType

type Search = app_commands.Range[str, 2, 100]

SEARCH_HINT = translated_text("Name, in any language", "params.search_name")


def _known(key: str, value: str, locale: Locale) -> str:
    """A translated value, or AniList's own word if it is a new one."""
    return messages(locale).get(f"{key}.{value}", value.replace("_", " ").capitalize())


def media_embed(media: Media, locale: Locale) -> discord.Embed:
    embed = abby_embed(media.title[:256], media.description or None)
    embed.url = media.url
    if media.color is not None:
        embed.colour = discord.Colour(media.color)
    if media.image:
        embed.set_thumbnail(url=media.image)

    kind = _known("anime.format", media.format, locale) if media.format else None
    fields = {
        "kind": ", ".join(str(part) for part in (kind, media.year) if part),
        "status": _known("anime.status", media.status, locale) if media.status else None,
        "score": f"{media.score}/100" if media.score else None,
        "episodes": media.episodes,
        "chapters": media.chapters,
        "volumes": media.volumes,
        "studio": media.studio,
    }
    for name, value in fields.items():
        if value:
            embed.add_field(name=t(f"anime.field.{name}", locale), value=str(value))
    if media.next_episode:
        number, at = media.next_episode
        embed.add_field(
            name=t("anime.field.next", locale),
            value=t("anime.next", locale, number=number, when=f"<t:{at}:R>"),
        )
    if media.genres:
        genres = ", ".join(_known("anime.genre", genre, locale) for genre in media.genres)
        embed.add_field(name=t("anime.field.genres", locale), value=genres, inline=False)
    native = f"{media.native_title} · " if media.native_title else ""
    embed.set_footer(text=f"{native}{anilist.NAME}")
    return embed


def character_embed(character: Character, locale: Locale) -> discord.Embed:
    embed = abby_embed(character.name[:256], character.description or None)
    embed.url = character.url
    if character.image:
        embed.set_thumbnail(url=character.image)
    if character.appears_in:
        embed.add_field(
            name=t("anime.field.appears_in", locale),
            value="\n".join(character.appears_in)[:1024],
            inline=False,
        )
    if character.other_names:
        embed.add_field(
            name=t("anime.field.other_names", locale),
            value=", ".join(character.other_names)[:1024],
            inline=False,
        )
    embed.add_field(name=t("anime.field.favourites", locale), value=str(character.favourites))
    native = f"{character.native_name} · " if character.native_name else ""
    embed.set_footer(text=f"{native}{anilist.NAME}")
    return embed


class Anime(commands.Cog):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot
        self.anilist = AniList(bot.external_api(anilist.NAME, anilist.BASE_URL))

    async def _show_media(self, interaction: AbbyInteraction, name: str, type_: MediaType) -> None:
        locale = await resolve_locale(interaction)
        await interaction.response.defer()
        found = await self.anilist.search_media(name, type_)
        labels = [f"{m.title} ({m.year})" if m.year else m.title for m in found]
        embeds = [media_embed(media, locale) for media in found]
        await ResultsView.show(interaction, labels, embeds, locale)

    @app_commands.command(
        name="anime", description=command_description("Look up an anime.", "anime")
    )
    @app_commands.describe(name=SEARCH_HINT)
    @outside_data_cooldown()
    async def anime(self, interaction: AbbyInteraction, name: Search) -> None:
        await self._show_media(interaction, name, MediaType.ANIME)

    @app_commands.command(
        name="manga",
        description=command_description("Look up a manga or a light novel.", "manga"),
    )
    @app_commands.describe(name=SEARCH_HINT)
    @outside_data_cooldown()
    async def manga(self, interaction: AbbyInteraction, name: Search) -> None:
        await self._show_media(interaction, name, MediaType.MANGA)

    @app_commands.command(
        name="character",
        description=command_description("Look up an anime or manga character.", "character"),
    )
    @app_commands.describe(name=SEARCH_HINT)
    @outside_data_cooldown()
    async def character(self, interaction: AbbyInteraction, name: Search) -> None:
        locale = await resolve_locale(interaction)
        await interaction.response.defer()
        found = await self.anilist.search_characters(name)
        labels = [f"{c.name} ({c.appears_in[0]})" if c.appears_in else c.name for c in found]
        embeds = [character_embed(character, locale) for character in found]
        await ResultsView.show(interaction, labels, embeds, locale)


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(Anime(bot))
