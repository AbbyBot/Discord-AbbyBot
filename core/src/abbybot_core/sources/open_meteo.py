"""Weather from Open-Meteo (https://open-meteo.com). No key; free for non-commercial use."""

import unicodedata
from dataclasses import dataclass
from datetime import date
from typing import Any

from abbybot_core.errors import ExternalNotFoundError
from abbybot_core.external import ExternalApi
from abbybot_core.i18n import Locale

NAME = "Open-Meteo"
PLACES_URL = "https://geocoding-api.open-meteo.com/v1"
FORECAST_URL = "https://api.open-meteo.com/v1"
PLACES_TTL = 24 * 3600
FORECAST_TTL = 10 * 60
DAYS = 3


@dataclass(frozen=True, slots=True)
class Day:
    date: date
    sky: str
    low: float
    high: float
    rain_chance: int | None


@dataclass(frozen=True, slots=True)
class Weather:
    """Temperatures in °C, wind in km/h."""

    place: str
    sky: str  # see ``sky_of``
    is_day: bool
    temperature: float
    feels_like: float
    humidity: int
    wind: float
    days: list[Day]


# WMO weather codes: each kind of sky starts at its code and lasts until the next one.
_SKIES = (
    (0, "clear"),
    (1, "partly_cloudy"),
    (3, "cloudy"),
    (45, "fog"),
    (51, "drizzle"),
    (61, "rain"),
    (71, "snow"),
    (80, "showers"),
    (85, "snow"),
    (95, "storm"),
)


def sky_of(code: int) -> str:
    return next(sky for start, sky in reversed(_SKIES) if code >= start)


class OpenMeteo:
    def __init__(self, places: ExternalApi, forecast: ExternalApi) -> None:
        self._places = places
        self._forecast = forecast

    async def weather(self, city: str, locale: Locale) -> Weather:
        """``city`` may add a region or country: "Santiago, Cuba"."""
        place = await self._find(city, locale)
        raw = await self._forecast.get_json(
            "/forecast",
            {
                # Two decimals are about a kilometre: nearby searches share the answer.
                "latitude": f"{place['latitude']:.2f}",
                "longitude": f"{place['longitude']:.2f}",
                "current": "temperature_2m,apparent_temperature,relative_humidity_2m,"
                "weather_code,wind_speed_10m,is_day",
                "daily": "temperature_2m_max,temperature_2m_min,"
                "precipitation_probability_max,weather_code",
                "timezone": "auto",
                "forecast_days": DAYS,
            },
            ttl=FORECAST_TTL,
        )
        now, daily = raw["current"], raw["daily"]
        parts = [place["name"], place.get("admin1"), place.get("country")]
        return Weather(
            place=", ".join(dict.fromkeys(part for part in parts if part)),
            sky=sky_of(now["weather_code"]),
            is_day=bool(now["is_day"]),
            temperature=now["temperature_2m"],
            feels_like=now["apparent_temperature"],
            humidity=now["relative_humidity_2m"],
            wind=now["wind_speed_10m"],
            days=[
                Day(date.fromisoformat(day), sky_of(code), low, high, rain)
                for day, code, low, high, rain in zip(
                    daily["time"],
                    daily["weather_code"],
                    daily["temperature_2m_min"],
                    daily["temperature_2m_max"],
                    daily["precipitation_probability_max"],
                    strict=True,
                )
            ],
        )

    async def _find(self, city: str, locale: Locale) -> dict[str, Any]:
        name, _, area = (part.strip() for part in city.partition(","))
        answer = await self._places.get_json(
            "/search",
            {"name": name.casefold(), "count": 20, "language": locale.value},
            ttl=PLACES_TTL,
        )
        places: list[dict[str, Any]] = answer.get("results") or []
        if area:
            fields = ("country", "country_code", "admin1", "admin2")
            places = [
                place
                for place in places
                if any(_plain(place.get(field) or "").startswith(_plain(area)) for field in fields)
            ]
        if not places:
            raise ExternalNotFoundError(NAME)
        return places[0]


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))
