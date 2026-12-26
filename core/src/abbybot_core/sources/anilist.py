"""Anime, manga and characters from AniList (https://docs.anilist.co). No key needed.

Its limit is low (30 requests per minute for everyone), so one search brings everything there is
to show about each result, and answers are kept for hours.
"""

import html
import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from abbybot_core.errors import ExternalNotFoundError, ExternalUnavailableError
from abbybot_core.external import ExternalApi

NAME = "AniList"
BASE_URL = "https://graphql.anilist.co"
TTL = 6 * 3600
RESULTS = 10

_MEDIA_QUERY = """
query ($search: String, $type: MediaType, $count: Int) {
  Page(perPage: $count) {
    media(search: $search, type: $type, isAdult: false, sort: SEARCH_MATCH) {
      siteUrl title { romaji english native } synonyms format status episodes chapters volumes
      averageScore popularity genres description(asHtml: false) startDate { year }
      coverImage { extraLarge color } studios(isMain: true) { nodes { name } }
      nextAiringEpisode { episode airingAt }
    }
  }
}"""

_CHARACTER_QUERY = """
query ($search: String, $count: Int) {
  Page(perPage: $count) {
    characters(search: $search, sort: SEARCH_MATCH) {
      siteUrl name { full native alternative } image { large } favourites
      description(asHtml: false)
      media(perPage: 3, sort: POPULARITY_DESC) { nodes { title { romaji } isAdult } }
    }
  }
}"""


class MediaType(StrEnum):
    ANIME = "ANIME"
    MANGA = "MANGA"


@dataclass(frozen=True, slots=True)
class Media:
    url: str
    title: str
    native_title: str | None
    format: str | None  # AniList's own names: TV, MOVIE, NOVEL...
    status: str | None  # FINISHED, RELEASING...
    year: int | None
    episodes: int | None
    chapters: int | None
    volumes: int | None
    score: int | None  # out of 100
    genres: list[str]
    description: str
    image: str | None
    color: int | None
    studio: str | None
    next_episode: tuple[int, int] | None  # number and Unix time


@dataclass(frozen=True, slots=True)
class Character:
    url: str
    name: str
    native_name: str | None
    other_names: list[str]
    description: str
    image: str | None
    favourites: int
    appears_in: list[str]


class AniList:
    def __init__(self, api: ExternalApi) -> None:
        self._api = api

    async def search_media(self, search: str, type_: MediaType) -> list[Media]:
        """The best match first. Raises :class:`ExternalNotFoundError` when there is none."""
        found = await self._search(_MEDIA_QUERY, "media", search, type=type_.value)
        # AniList puts short titles that contain the words before famous ones.
        found.sort(key=lambda m: (not _is_called(m, search), -(m["popularity"] or 0)))
        return [_media(m) for m in found]

    async def search_characters(self, search: str) -> list[Character]:
        """The most loved first. Raises :class:`ExternalNotFoundError` when there is none."""
        try:
            found = await self._search(_CHARACTER_QUERY, "characters", search)
        except ExternalNotFoundError:
            # Some are listed without their surname: "Levi Ackerman" is just "Levi".
            first, *others = search.split()
            if not others or len(first) < 3:
                raise
            found = await self._search(_CHARACTER_QUERY, "characters", first)
        found = [c for c in found if not any(m["isAdult"] for m in c["media"]["nodes"])]
        if not found:
            raise ExternalNotFoundError(NAME)
        found.sort(key=lambda c: -(c["favourites"] or 0))
        return [_character(c) for c in found]

    async def _search(
        self, query: str, field: str, search: str, **variables: str
    ) -> list[dict[str, Any]]:
        search = " ".join(search.split()).casefold()  # more searches share the same answer
        body = {"query": query, "variables": {"search": search, "count": RESULTS, **variables}}
        answer = await self._api.post_json("/", body, ttl=TTL)
        try:
            # A new list: sorting must not touch the cached answer.
            found = list(answer["data"]["Page"][field])
        except (KeyError, TypeError):  # GraphQL reports some failures inside a normal answer
            raise ExternalUnavailableError(NAME) from None
        if not found:
            raise ExternalNotFoundError(NAME)
        return found


def _is_called(media: dict[str, Any], search: str) -> bool:
    names = [*media["title"].values(), *(media["synonyms"] or [])]
    return _plain(search) in {_plain(name) for name in names if name}


def _plain(name: str) -> str:
    return "".join(c for c in name.casefold() if c.isalnum())


def _media(raw: dict[str, Any]) -> Media:
    title, cover, airing = raw["title"], raw["coverImage"] or {}, raw["nextAiringEpisode"]
    studios = raw["studios"]["nodes"]
    return Media(
        url=raw["siteUrl"],
        title=title["english"] or title["romaji"] or title["native"],
        native_title=title["native"],
        format=raw["format"],
        status=raw["status"],
        year=(raw["startDate"] or {}).get("year"),
        episodes=raw["episodes"],
        chapters=raw["chapters"],
        volumes=raw["volumes"],
        score=raw["averageScore"],
        genres=raw["genres"] or [],
        description=clean_text(raw["description"]),
        image=cover.get("extraLarge"),
        color=int(cover["color"].lstrip("#"), 16) if cover.get("color") else None,
        studio=studios[0]["name"] if studios else None,
        next_episode=(airing["episode"], airing["airingAt"]) if airing else None,
    )


def _character(raw: dict[str, Any]) -> Character:
    name = raw["name"]
    return Character(
        url=raw["siteUrl"],
        name=name["full"] or name["native"],
        native_name=name["native"],
        other_names=[other for other in name["alternative"] or [] if other],
        description=clean_text(raw["description"]),
        image=(raw["image"] or {}).get("large"),
        favourites=raw["favourites"] or 0,
        appears_in=[m["title"]["romaji"] for m in raw["media"]["nodes"] if m["title"]["romaji"]],
    )


_TAG = re.compile(r"<[^>]*>")
_SPOILER = re.compile(r"~!(.*?)!~", re.DOTALL)
_BLANK_LINES = re.compile(r"\s*\n\s*\n\s*")


def clean_text(text: str | None, limit: int = 600) -> str:
    """AniList's mix of HTML and its own marks, as Discord text. Spoilers stay hidden."""
    text = html.unescape(_TAG.sub("", (text or "").replace("<br>", "\n")))
    text = _SPOILER.sub(lambda match: f"||{' '.join(match[1].split())}||", text)
    text = _BLANK_LINES.sub("\n\n", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip()
    # Never leave a spoiler open: what is behind it would be readable.
    if cut.count("||") % 2:
        cut = cut[: cut.rindex("||")].rstrip()
    return f"{cut}…"
