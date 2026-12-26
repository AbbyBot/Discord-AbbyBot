"""/image: apply an effect to a picture. The heavy work runs in the worker, not in the bot."""

import asyncio
import io

import discord
from discord import app_commands
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.ui import AbbyInteraction, command_description, resolve_locale
from abbybot_bot.ui.translator import translated_text
from abbybot_core.db.models import JobStatus
from abbybot_core.errors import ImageTooLargeError
from abbybot_core.i18n import t
from abbybot_core.images import MAX_INPUT_BYTES, ImageEffect

RESULT_TIMEOUT = 60.0
EFFECT_CHOICES = [
    app_commands.Choice(
        name=translated_text(effect.value.capitalize(), f"image.effect.{effect.value}"),
        value=effect.value,
    )
    for effect in ImageEffect
]


class Images(commands.Cog):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot

    @app_commands.command(
        name="image",
        description=command_description("Apply an effect to an image.", "image"),
    )
    @app_commands.choices(effect=EFFECT_CHOICES)
    async def image(
        self,
        interaction: AbbyInteraction,
        effect: app_commands.Choice[str],
        picture: discord.Attachment,
    ) -> None:
        images = self.bot.services.images
        assert images is not None  # the cog is only loaded when images are available
        locale = await resolve_locale(interaction)
        if picture.size > MAX_INPUT_BYTES:  # check before downloading anything
            raise ImageTooLargeError(picture.size, MAX_INPUT_BYTES)

        await interaction.response.defer(thinking=True)
        job_id = await images.submit(
            guild_id=interaction.guild_id,
            user_id=interaction.user.id,
            effect=ImageEffect(effect.value),
            data=await picture.read(),
        )
        try:
            async with asyncio.timeout(RESULT_TIMEOUT):
                state = await images.wait(job_id)
        except TimeoutError:
            await interaction.followup.send(t("image.timeout", locale), ephemeral=True)
            return

        if state.status is not JobStatus.SUCCEEDED:
            key = "image.invalid" if state.error == "invalid_image" else "image.failed"
            await interaction.followup.send(t(key, locale), ephemeral=True)
            return
        result = await images.output(state)
        file = discord.File(io.BytesIO(result), filename=f"abby-{state.effect.value}.png")
        await interaction.followup.send(file=file)
        await images.discard_output(state)


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(Images(bot))
