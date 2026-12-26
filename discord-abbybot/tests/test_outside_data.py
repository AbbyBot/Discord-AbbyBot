"""Commands that show third-party data."""

from datetime import date
from types import SimpleNamespace
from typing import Any

import discord
import pytest

from abbybot_bot.cogs.anime import media_embed
from abbybot_bot.cogs.pictures import REACTION_CHOICES, Pictures
from abbybot_bot.cogs.weather import EMOJIS, weather_embed
from abbybot_bot.ui.views import ResultsView
from abbybot_core.i18n import Locale
from abbybot_core.sources.anilist import Media
from abbybot_core.sources.open_meteo import _SKIES, Day, Weather
from abbybot_core.sources.pictures import Picture

OPTED_OUT = 66


class Interaction:
    def __init__(self) -> None:
        self.user: Any = SimpleNamespace(id=1, display_name="Marie_x")
        self.guild = None
        self.locale = discord.Locale.american_english
        self.sent: list[dict[str, Any]] = []
        self.edited: list[dict[str, Any]] = []
        self.deferred = False
        self.response = SimpleNamespace(
            send_message=self._send, defer=self._defer, edit_message=self._edit
        )
        self.followup = SimpleNamespace(send=self._send)

    async def _send(self, content: str | None = None, **options: Any) -> Any:
        self.sent.append({"content": content, **options})
        return SimpleNamespace(edit=self._edit)

    async def _defer(self) -> None:
        self.deferred = True

    async def _edit(self, **options: Any) -> None:
        self.edited.append(options)


async def react(user: Any) -> Interaction:
    async def participates(user_id: int) -> bool:
        return user_id != OPTED_OUT

    async def reaction(_: Any) -> Picture:
        return Picture("https://x/hug.gif", "K-On!")

    bot: Any = SimpleNamespace(
        external_api=lambda *_: None,
        services=SimpleNamespace(users=SimpleNamespace(participates=participates)),
    )
    cog = Pictures(bot)
    cog.pictures = SimpleNamespace(reaction=reaction)  # type: ignore[assignment]
    interaction: Any = Interaction()
    await cog.react.callback(cog, interaction, REACTION_CHOICES[0], user)  # type: ignore[arg-type]
    result: Interaction = interaction
    return result


async def test_react() -> None:
    target = SimpleNamespace(id=2, mention="<@2>")
    message = (await react(target)).sent[0]
    assert message["content"] == "**Marie\\_x** hugs <@2>."
    assert message["allowed_mentions"].users == [target]
    for alone in (None, SimpleNamespace(id=1, mention="<@1>")):
        assert (await react(alone)).sent[0]["content"] == "**Marie\\_x** needs a hug."


async def test_nobody_reacts_to_people_who_opted_out() -> None:
    interaction = await react(SimpleNamespace(id=OPTED_OUT, mention="<@66>"))
    assert interaction.sent[0]["ephemeral"] is True
    assert not interaction.deferred


async def test_results_menu() -> None:
    searching: Any = Interaction()
    embeds = [discord.Embed(title="A"), discord.Embed(title="B")]
    await ResultsView.show(searching, ["A", "B"], embeds, Locale.EN)
    view = searching.sent[0]["view"]
    assert searching.sent[0]["embed"] is embeds[0]

    stranger: Any = Interaction()
    stranger.user.id = 9
    assert not await view.interaction_check(stranger)
    view._menu._values = ["1"]
    await view._choose(searching)
    assert searching.edited[-1]["embed"] is embeds[1]
    await view.on_timeout()
    assert searching.edited[-1] == {"view": None}


async def test_a_single_result_has_no_menu() -> None:
    searching: Any = Interaction()
    await ResultsView.show(searching, ["A"], [discord.Embed(title="A")], Locale.EN)
    assert "view" not in searching.sent[0]


@pytest.mark.parametrize("locale", list(Locale))
def test_embeds_survive_missing_and_new_values(locale: Locale) -> None:
    empty = Media(
        "https://a",
        "T",
        None,
        "NEW_KIND",
        None,
        None,
        None,
        None,
        None,
        None,
        ["New"],
        "",
        None,
        None,
        None,
        None,
    )
    embed = media_embed(empty, locale)
    assert [field.value for field in embed.fields] == ["New kind", "New"]


def test_weather_embed() -> None:
    day = Day(date(2026, 12, 25), "rain", 13.5, 23.6, 80)
    weather = Weather("Santiago, Chile", "clear", False, 18.4, 16.6, 44, 6.0, [day, day])
    spanish = weather_embed(weather, Locale.ES)
    assert spanish.description == "🌙 **18 °C**, despejado"
    assert "**Hoy**" in (spanish.fields[-1].value or "")
    assert "**Viernes**" in (spanish.fields[-1].value or "")
    assert "°F" in (weather_embed(weather, Locale.EN).description or "")
    assert {sky for _, sky in _SKIES} == set(EMOJIS)
