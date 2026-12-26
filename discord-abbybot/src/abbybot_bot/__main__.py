"""Entry point: ``uv run abbybot-bot`` (or ``python -m abbybot_bot``)."""

import asyncio
import contextlib
import logging
import sys

from pydantic import ValidationError

from abbybot_bot.bot import AbbyBot
from abbybot_bot.config import BotSettings, get_bot_settings
from abbybot_core.db.schema import require_current_schema
from abbybot_core.log import configure_logging

log = logging.getLogger("abbybot_bot")


async def run(settings: BotSettings) -> None:
    async with AbbyBot(settings) as bot:
        await bot.start(settings.discord_token.get_secret_value())


def main() -> None:
    try:
        settings = get_bot_settings()
    except ValidationError as error:
        sys.exit(f"Invalid configuration (check your .env):\n{error}")

    configure_logging(settings.log_level)
    require_current_schema(settings.database_url)
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(run(settings))
    log.info("AbbyBot stopped")


if __name__ == "__main__":
    main()
