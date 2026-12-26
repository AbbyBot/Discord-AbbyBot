"""Third-party services, with answers shaped like the real ones."""

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest

from abbybot_core.cache import MemoryCache
from abbybot_core.errors import ExternalNotFoundError, ExternalUnavailableError
from abbybot_core.external import ExternalApi
from abbybot_core.i18n import Locale, messages
from abbybot_core.sources.anilist import AniList, MediaType, clean_text
from abbybot_core.sources.open_meteo import _SKIES, OpenMeteo, sky_of
from abbybot_core.sources.pictures import Animal, Pictures, Reaction


class Web:
    def __init__(self) -> None:
        self.answers: dict[str, Any] = {}
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(200, json=self.answers[request.url.path])


@pytest.fixture
def web() -> Web:
    return Web()


@pytest.fixture
async def api(web: Web) -> AsyncIterator[ExternalApi]:
    async with httpx.AsyncClient(transport=httpx.MockTransport(web)) as http:
        yield ExternalApi(http, MemoryCache(), name="Test", base_url="https://x.example")


def media(title: str, popularity: int, **extra: Any) -> dict[str, Any]:
    return {
        "siteUrl": "https://anilist.co/anime/1",
        "title": {"romaji": title, "english": None, "native": None},
        "synonyms": [],
        "format": "TV",
        "status": "FINISHED",
        "episodes": 12,
        "chapters": None,
        "volumes": None,
        "averageScore": 87,
        "popularity": popularity,
        "genres": ["Music"],
        "description": None,
        "startDate": {"year": 2022},
        "coverImage": {"extraLarge": "https://x/y.png", "color": "#e4bb50"},
        "studios": {"nodes": []},
        "nextAiringEpisode": {"episode": 3, "airingAt": 1700000000},
    } | extra


async def test_famous_and_exact_titles_go_first(api: ExternalApi, web: Web) -> None:
    found = [media("Aitata Bocchi", 10), media("Bocchi the Rock!", 9000), media("Bocchi", 1)]
    web.answers["/"] = {"data": {"Page": {"media": found}}}
    anilist = AniList(api)
    results = await anilist.search_media("  BOCCHI ", MediaType.ANIME)
    assert [m.title for m in results] == ["Bocchi", "Bocchi the Rock!", "Aitata Bocchi"]
    assert results[0].color == 0xE4BB50 and results[0].next_episode == (3, 1700000000)

    await anilist.search_media("bocchi", MediaType.ANIME)
    assert len(web.requests) == 1  # the same search, written differently
    sent = json.loads(web.requests[0].content)
    assert sent["variables"]["search"] == "bocchi" and "isAdult: false" in sent["query"]


async def test_nothing_found_and_graphql_errors(api: ExternalApi, web: Web) -> None:
    web.answers["/"] = {"data": {"Page": {"media": []}}}
    with pytest.raises(ExternalNotFoundError):
        await AniList(api).search_media("nope", MediaType.MANGA)
    web.answers["/"] = {"errors": [{"message": "x"}], "data": None}
    with pytest.raises(ExternalUnavailableError):
        await AniList(api).search_media("other", MediaType.MANGA)


async def test_characters_from_adult_works_are_left_out(api: ExternalApi, web: Web) -> None:
    def character(name: str, adult: bool) -> dict[str, Any]:
        return {
            "siteUrl": "https://anilist.co/character/1",
            "name": {"full": name, "native": None, "alternative": ["", "B"]},
            "image": None,
            "favourites": 5,
            "description": None,
            "media": {"nodes": [{"title": {"romaji": "Show"}, "isAdult": adult}]},
        }

    found = [character("Hidden", True), character("Hitori", False)]
    web.answers["/"] = {"data": {"Page": {"characters": found}}}
    results = await AniList(api).search_characters("hitori")
    assert [c.name for c in results] == ["Hitori"]
    assert results[0].other_names == ["B"]


async def test_characters_listed_without_surname() -> None:
    searches: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        searches.append(json.loads(request.content)["variables"]["search"])
        levi = {
            "siteUrl": "https://anilist.co/character/1",
            "name": {"full": "Levi", "native": None, "alternative": []},
            "image": None,
            "favourites": 5,
            "description": None,
            "media": {"nodes": []},
        }
        found = [levi] if searches[-1] == "levi" else []
        return httpx.Response(200, json={"data": {"Page": {"characters": found}}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(answer)) as http:
        api = ExternalApi(http, MemoryCache(), name="Test", base_url="https://x.example")
        found = await AniList(api).search_characters("Levi Ackerman")
        assert found[0].name == "Levi" and searches == ["levi ackerman", "levi"]
        with pytest.raises(ExternalNotFoundError):
            await AniList(api).search_characters("Nobody")


def test_descriptions() -> None:
    assert clean_text("One &amp; <i>two</i><br>\n<br>\nthree") == "One & two\n\nthree"
    assert clean_text("He ~!dies\nsoon!~.") == "He ||dies soon||."
    assert clean_text(None) == ""
    cut = clean_text("word " * 10 + "~!" + "secret " * 50 + "!~", limit=100)
    assert "secret" not in cut and cut.endswith("…")


PLACES = [
    {"name": "Santiago", "latitude": -33.456, "longitude": -70.648, "country": "Chile"},
    {"name": "Santiago", "latitude": 20.02, "longitude": -75.8, "country": "Cuba"},
    {"name": "Santiago", "latitude": 8.1, "longitude": -80.9, "country": "Panamá"},
]


@pytest.mark.parametrize(
    ("city", "country"),
    [("Santiago", "Chile"), ("santiago, cuba", "Cuba"), ("Santiago, panama", "Panamá")],
)
async def test_weather(api: ExternalApi, web: Web, city: str, country: str) -> None:
    web.answers["/search"] = {"results": PLACES}
    web.answers["/forecast"] = {
        "current": {
            "temperature_2m": 18.4,
            "apparent_temperature": 16.6,
            "relative_humidity_2m": 44,
            "weather_code": 63,
            "wind_speed_10m": 6.0,
            "is_day": 0,
        },
        "daily": {
            "time": ["2026-12-25"],
            "temperature_2m_max": [23.6],
            "temperature_2m_min": [13.5],
            "precipitation_probability_max": [None],
            "weather_code": [0],
        },
    }
    weather = await OpenMeteo(api, api).weather(city, Locale.ES)
    assert weather.place == f"Santiago, {country}"
    assert (weather.sky, weather.is_day, weather.days[0].sky) == ("rain", False, "clear")


async def test_unknown_city(api: ExternalApi, web: Web) -> None:
    source = OpenMeteo(api, api)
    web.answers["/search"] = {"generationtime_ms": 1}  # what it says when there is nothing
    with pytest.raises(ExternalNotFoundError):
        await source.weather("Xyz", Locale.EN)
    web.answers["/search"] = {"results": PLACES}
    with pytest.raises(ExternalNotFoundError):
        await source.weather("Santiago, France", Locale.EN)


def test_skies() -> None:
    codes = {0: "clear", 2: "partly_cloudy", 3: "cloudy", 48: "fog", 67: "rain", 77: "snow"}
    codes |= {82: "showers", 86: "snow", 99: "storm"}
    assert {code: sky_of(code) for code in codes} == codes
    for locale in Locale:
        assert {f"weather.sky.{sky}" for _, sky in _SKIES} <= set(messages(locale))


async def test_pictures(api: ExternalApi, web: Web) -> None:
    pictures = Pictures(api, api, api)
    web.answers = {
        "/images/search": [{"url": "https://x/cat.jpg"}],
        "/breeds/image/random": {"message": "http://not-secure/dog.jpg"},
        "/hug": {"results": [{"url": "https://x/hug.gif", "anime_name": "K-On!"}]},
    }
    assert (await pictures.animal(Animal.CAT)).url == "https://x/cat.jpg"
    assert (await pictures.reaction(Reaction.HUG)).source == "K-On! · Test"
    with pytest.raises(ExternalUnavailableError):
        await pictures.animal(Animal.DOG)


def test_every_reaction_has_its_texts() -> None:
    keys = {f"react.{kind}.{r.value}" for kind in ("name", "alone", "to") for r in Reaction}
    for locale in Locale:
        assert keys <= set(messages(locale))
