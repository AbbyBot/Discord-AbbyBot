"""Answers private messages: AbbyBot only works in servers, and here is how to add her.

The commands do not work there either, except /privacy: see ``AbbyCommandTree``. What people write
is not saved.
"""

import discord
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.ui import abby_embed
from abbybot_bot.ui.channels import send_safely
from abbybot_core.cache import MemoryCache
from abbybot_core.i18n import Locale, t
from abbybot_core.permissions import invite_url

# Once per person in this time, so that writing a lot does not get a lot of answers.
QUIET_FOR = 3600.0


def _in_every_language(key: str, separator: str) -> str:
    """Discord does not say which language the author of a message uses."""
    return separator.join(t(key, locale) for locale in Locale)


def only_servers_embed() -> discord.Embed:
    return abby_embed(description=_in_every_language("direct_messages.only_servers", "\n\n"))


def links_view(application_id: int, web_url: str | None) -> discord.ui.View:
    view = discord.ui.View(timeout=None)
    links = [("direct_messages.invite", invite_url(application_id))]
    if web_url and web_url.startswith("https://"):  # not the address used while developing
        links.append(("direct_messages.website", web_url))
    for key, url in links:
        view.add_item(discord.ui.Button(label=_in_every_language(key, " · "), url=url))
    view.stop()  # links need no answer from AbbyBot, so there is nothing to wait for
    return view


class DirectMessages(commands.Cog):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot
        self._answered = MemoryCache(default_ttl=QUIET_FOR)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.guild is not None or message.author.bot or message.is_system():
            return
        if self.bot.application_id is None or (await self.bot.get_context(message)).valid:
            return  # an owner command like "@AbbyBot sync"
        key = str(message.author.id)
        if await self._answered.get(key):
            return
        await self._answered.set(key, True)
        if not await self.bot.services.users.participates(message.author.id):
            return
        await send_safely(
            message.channel,
            embed=only_servers_embed(),
            view=links_view(self.bot.application_id, self.bot.settings.web_url),
        )


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(DirectMessages(bot))
