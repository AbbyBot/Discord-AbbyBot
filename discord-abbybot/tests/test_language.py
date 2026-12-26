"""/language, with stand-ins for the Discord objects."""

from types import SimpleNamespace
from typing import Any

import discord
import pytest

from abbybot_bot.cogs.language import LANGUAGE_CHOICES, Language
from abbybot_bot.ui.checks import needed_permissions
from abbybot_bot.ui.errors import RefusedError
from abbybot_core.i18n import Locale
from abbybot_core.services import Actor, GuildSettings

ADMIN = discord.Permissions(administrator=True)
# Everything except being an administrator: not enough in the dashboard either.
ALMOST = discord.Permissions(discord.Permissions.all().value & ~ADMIN.value)
SPANISH = next(choice for choice in LANGUAGE_CHOICES if choice.value == "es")


async def _set_language(can: discord.Permissions) -> tuple[list[Any], list[str]]:
    changes: list[Any] = []
    answers: list[str] = []

    async def get_or_register(_: Any) -> GuildSettings:
        return GuildSettings(1, Locale.EN, True)

    async def update(guild_id: int, *, locale: Locale, actor: Actor) -> GuildSettings:
        changes.append((guild_id, locale, actor))
        return GuildSettings(guild_id, locale, True)

    async def send_message(text: str) -> None:
        answers.append(text)

    guilds = SimpleNamespace(get_or_register=get_or_register, update=update)
    bot: Any = SimpleNamespace(services=SimpleNamespace(guilds=guilds))
    interaction: Any = SimpleNamespace(
        client=bot,
        guild=SimpleNamespace(id=1, name="Home", owner_id=5, member_count=4),
        user=SimpleNamespace(id=7, name="abby_fan"),
        permissions=can,
        response=SimpleNamespace(send_message=send_message),
    )
    cog = Language(bot)
    callback: Any = cog.set.callback
    try:
        await callback(cog, interaction, SPANISH)
    except RefusedError as error:
        answers.append(error.key)
    return changes, answers


async def test_administrators_change_the_language() -> None:
    changes, answers = await _set_language(ADMIN)
    assert changes == [(1, Locale.ES, Actor(7, "abby_fan"))]  # signed, for the history
    assert "español" in answers[0]  # already in the new language


@pytest.mark.parametrize("can", [ALMOST, discord.Permissions.none()])
async def test_nobody_else_can_even_if_the_server_hands_them_the_command(
    can: discord.Permissions,
) -> None:
    assert await _set_language(can) == ([], ["errors.administrators_only"])


async def test_info_is_for_everyone() -> None:
    sent: list[Any] = []

    async def get_or_register(_: Any) -> GuildSettings:
        return GuildSettings(1, Locale.ES, True)

    async def send_message(*, embed: discord.Embed, ephemeral: bool) -> None:
        assert ephemeral
        sent.append(embed)

    guilds = SimpleNamespace(get_or_register=get_or_register)
    bot: Any = SimpleNamespace(services=SimpleNamespace(guilds=guilds))
    interaction: Any = SimpleNamespace(
        client=bot,
        guild=SimpleNamespace(id=1, name="Home", owner_id=5, member_count=4),
        permissions=discord.Permissions.none(),
        response=SimpleNamespace(send_message=send_message),
    )
    cog = Language(bot)
    callback: Any = cog.info.callback
    await callback(cog, interaction)
    assert [field.value for field in sent[0].fields] == ["Español", "English, Español"]


def test_only_set_asks_for_a_permission() -> None:
    """Which hides it in /help and marks it on the website."""
    assert needed_permissions(Language.set) == ADMIN
    assert needed_permissions(Language.info) is None


def test_every_language_can_be_chosen() -> None:
    assert [choice.value for choice in LANGUAGE_CHOICES] == [locale.value for locale in Locale]
