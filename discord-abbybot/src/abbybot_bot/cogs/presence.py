"""Changes what AbbyBot is watching, playing or listening to every now and then."""

import logging

from discord.ext import commands, tasks

from abbybot_bot.activities import shuffled_activities
from abbybot_bot.bot import AbbyBot

log = logging.getLogger(__name__)

CHANGE_EVERY = 30  # minutes


class Presence(commands.Cog):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot
        self._activities = shuffled_activities()

    async def cog_unload(self) -> None:
        self.rotate.cancel()

    @commands.Cog.listener()
    async def on_ready(self) -> None:
        if not self.rotate.is_running():  # on_ready may fire several times
            self.rotate.start()

    @tasks.loop(minutes=CHANGE_EVERY)
    async def rotate(self) -> None:
        activity = next(self._activities)
        self.bot.activity = activity  # what discord.py announces when it reconnects
        try:
            await self.bot.change_presence(activity=activity)
        except Exception as error:  # an exception would stop the loop for good
            log.warning("Could not change the activity: %r", error)


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(Presence(bot))
