"""/set_language, with stand-ins for the Discord objects."""

from types import SimpleNamespace
from typing import Any

import discord
import pytest
from discord import app_commands

from abbybot_bot.cogs.admin import LANGUAGE_CHOICES, Admin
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
    cog = Admin(bot)
    callback: Any = cog.set_language.callback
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


def test_discord_hides_it_from_everyone_else() -> None:
    command = Admin.set_language
    assert isinstance(command, app_commands.Command)
    assert command.default_permissions == ADMIN and command.guild_only


def test_every_language_can_be_chosen() -> None:
    assert [choice.value for choice in LANGUAGE_CHOICES] == [locale.value for locale in Locale]
