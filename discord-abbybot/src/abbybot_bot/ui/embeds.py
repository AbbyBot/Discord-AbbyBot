"""AbbyBot's embed style, in one place."""

import discord

BRAND_COLOR = discord.Colour.from_rgb(145, 61, 33)


def abby_embed(title: str | None = None, description: str | None = None) -> discord.Embed:
    return discord.Embed(title=title, description=description, colour=BRAND_COLOR)
