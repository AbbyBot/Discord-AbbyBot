"""/weather, with data from Open-Meteo."""

import discord
from discord import app_commands
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.ui import AbbyInteraction, command_description, resolve_locale
from abbybot_bot.ui.checks import outside_data_cooldown
from abbybot_bot.ui.embeds import abby_embed
from abbybot_bot.ui.translator import translated_text
from abbybot_core.i18n import Locale, t
from abbybot_core.sources import open_meteo
from abbybot_core.sources.open_meteo import OpenMeteo, Weather

EMOJIS = {
    "clear": "☀️",
    "partly_cloudy": "⛅",
    "cloudy": "☁️",
    "fog": "🌫️",
    "drizzle": "🌦️",
    "rain": "🌧️",
    "snow": "🌨️",
    "showers": "🌧️",
    "storm": "⛈️",
}


def degrees(celsius: float, locale: Locale) -> str:
    text = f"{round(celsius)} °C"
    return f"{text} ({round(celsius * 9 / 5 + 32)} °F)" if locale is Locale.EN else text


def weather_embed(weather: Weather, locale: Locale) -> discord.Embed:
    emoji = "🌙" if weather.sky == "clear" and not weather.is_day else EMOJIS[weather.sky]
    embed = abby_embed(
        weather.place[:256],
        f"{emoji} **{degrees(weather.temperature, locale)}**, "
        f"{t(f'weather.sky.{weather.sky}', locale)}",
    )
    embed.add_field(name=t("weather.feels_like", locale), value=degrees(weather.feels_like, locale))
    embed.add_field(name=t("weather.humidity", locale), value=f"{weather.humidity} %")
    embed.add_field(name=t("weather.wind", locale), value=f"{round(weather.wind)} km/h")
    lines = []
    for index, day in enumerate(weather.days):
        name = t("weather.today" if index == 0 else f"weather.day.{day.date.weekday()}", locale)
        line = (
            f"{EMOJIS[day.sky]} **{name}**: {degrees(day.low, locale)} / "
            f"{degrees(day.high, locale)}"
        )
        if day.rain_chance:
            line += f", {t('weather.rain_chance', locale, chance=day.rain_chance)}"
        lines.append(line)
    embed.add_field(name=t("weather.forecast", locale), value="\n".join(lines), inline=False)
    embed.set_footer(text=open_meteo.NAME)
    return embed


class WeatherCog(commands.Cog, name="Weather"):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot
        self.source = OpenMeteo(
            bot.external_api(open_meteo.NAME, open_meteo.PLACES_URL),
            bot.external_api(open_meteo.NAME, open_meteo.FORECAST_URL),
        )

    @app_commands.command(
        name="weather",
        description=command_description("See the weather of a city.", "weather"),
    )
    @app_commands.describe(
        city=translated_text("For example: Santiago, or Santiago, Cuba", "params.city")
    )
    @outside_data_cooldown()
    async def weather(
        self, interaction: AbbyInteraction, city: app_commands.Range[str, 2, 100]
    ) -> None:
        locale = await resolve_locale(interaction)
        await interaction.response.defer()
        weather = await self.source.weather(city, locale)
        await interaction.followup.send(embed=weather_embed(weather, locale))


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(WeatherCog(bot))
