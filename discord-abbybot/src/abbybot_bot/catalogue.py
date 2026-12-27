"""The list of commands shown in the public website, taken from the commands themselves.

After adding or changing a command: ``uv run python -m abbybot_bot.catalogue``. A test fails when
the website's copy is out of date.
"""

import asyncio
import json
from pathlib import Path
from typing import Any

from discord import app_commands

from abbybot_bot.bot import EXTENSIONS, IMAGE_EXTENSION, AbbyBot
from abbybot_bot.config import BotSettings
from abbybot_bot.ui.checks import needed_permissions
from abbybot_bot.ui.translator import describe_command
from abbybot_core.i18n import Locale, t

WEBSITE_COPY = Path(__file__).parents[3] / "web/src/site/commands.json"

# Module of the command -> group in the website. Every module with commands must be here.
GROUPS = {
    "moderation": "moderation",
    "anime": "fun",
    "fun": "fun",
    "pictures": "fun",
    "images": "fun",
    "radio": "fun",
    "birthdays": "everyday",
    "weather": "everyday",
    "general": "everyday",
    "language": "everyday",
    "privacy": "privacy",
}


def _entry(command: app_commands.Command[Any, Any, Any]) -> dict[str, Any]:
    needed = [name for name, on in needed_permissions(command) or () if on]
    return {
        "name": command.qualified_name,
        "group": GROUPS[command.callback.__module__.rpartition(".")[2]],
        "params": [{"name": p.display_name, "required": p.required} for p in command.parameters],
        "description": {locale.value: describe_command(command, locale) for locale in Locale},
        "permission": {
            locale.value: ", ".join(t(f"moderation.permission.{n}", locale) for n in needed)
            for locale in Locale
        }
        if needed
        else None,
    }


async def build(settings: BotSettings) -> str:
    bot = AbbyBot(settings)
    for extension in (*EXTENSIONS, IMAGE_EXTENSION):
        await bot.load_extension(extension)
    found = [c for c in bot.tree.walk_commands() if isinstance(c, app_commands.Command)]
    for extension in list(bot.extensions):
        await bot.unload_extension(extension)
    entries = [_entry(c) for c in sorted(found, key=lambda c: c.qualified_name)]
    return json.dumps(entries, ensure_ascii=False, indent=2) + "\n"


if __name__ == "__main__":
    WEBSITE_COPY.write_text(asyncio.run(build(BotSettings())))  # type: ignore[call-arg]
    print(f"Updated {WEBSITE_COPY}")
