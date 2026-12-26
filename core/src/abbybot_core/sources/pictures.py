"""Random pictures: animals, and anime GIFs for reactions. No keys needed."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from abbybot_core.errors import ExternalUnavailableError
from abbybot_core.external import ExternalApi

CATS = ("The Cat API", "https://api.thecatapi.com/v1")
DOGS = ("Dog CEO", "https://dog.ceo/api")
GIFS = ("nekos.best", "https://nekos.best/api/v2")


class Animal(StrEnum):
    CAT = "cat"
    DOG = "dog"


class Reaction(StrEnum):
    """Named as in nekos.best."""

    HUG = "hug"
    PAT = "pat"
    CUDDLE = "cuddle"
    KISS = "kiss"
    HIGHFIVE = "highfive"
    WAVE = "wave"
    POKE = "poke"
    TICKLE = "tickle"
    BONK = "bonk"
    SLAP = "slap"
    DANCE = "dance"
    HAPPY = "happy"
    LAUGH = "laugh"
    BLUSH = "blush"
    CRY = "cry"
    ANGRY = "angry"
    SHOCKED = "shocked"
    FACEPALM = "facepalm"


@dataclass(frozen=True, slots=True)
class Picture:
    url: str
    source: str  # who to credit


class Pictures:
    def __init__(self, cats: ExternalApi, dogs: ExternalApi, gifs: ExternalApi) -> None:
        self._cats, self._dogs, self._gifs = cats, dogs, gifs

    async def animal(self, animal: Animal) -> Picture:
        if animal is Animal.CAT:
            answer = await self._cats.get_json("/images/search")
            return _picture(self._cats, lambda: answer[0]["url"])
        answer = await self._dogs.get_json("/breeds/image/random")
        return _picture(self._dogs, lambda: answer["message"])

    async def reaction(self, reaction: Reaction) -> Picture:
        answer = await self._gifs.get_json(f"/{reaction.value}")
        picture = _picture(self._gifs, lambda: answer["results"][0]["url"])
        anime = answer["results"][0].get("anime_name")
        return Picture(picture.url, f"{anime} · {picture.source}" if anime else picture.source)


def _picture(api: ExternalApi, find_url: Any) -> Picture:
    try:
        url = find_url()
    except (KeyError, IndexError, TypeError):
        url = None
    if not isinstance(url, str) or not url.startswith("https://"):
        raise ExternalUnavailableError(api.name)
    return Picture(url, api.name)
