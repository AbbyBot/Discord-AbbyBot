"""General-purpose commands: /ping, /help, /code."""

import math
import random
import re

import discord
from discord import app_commands
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.ui import AbbyInteraction, abby_embed, command_description, resolve_locale
from abbybot_bot.ui.assets import asset_exists, asset_file
from abbybot_bot.ui.errors import handle_command_error
from abbybot_bot.ui.translator import describe_command
from abbybot_core.i18n import DEFAULT_LOCALE, Locale, t
from abbybot_core.services.latency import rate_latency

MESSAGE_LIMIT = 2000
CODE_INPUT_LIMIT = 1900
LANGUAGE_PATTERN = re.compile(r"[A-Za-z0-9+#-]{0,20}")
ADMIN_MARK = " 🔒"


def format_code_block(code: str, language: str = "") -> str:
    """Wrap ``code`` in a Markdown code block, neutralizing fences inside it."""
    safe = code.replace("```", "`​``")
    return f"```{language}\n{safe}\n```"


def is_admin_only(command: app_commands.Command | app_commands.Group) -> bool:  # type: ignore[type-arg]
    permissions = command.default_permissions
    return permissions is not None and permissions.administrator


class CodeModal(discord.ui.Modal):
    def __init__(self, locale: Locale) -> None:
        super().__init__(title=t("code.modal_title", locale))
        self.locale = locale
        self.language: discord.ui.TextInput[CodeModal] = discord.ui.TextInput(
            label=t("code.language_label", locale),
            placeholder=t("code.language_placeholder", locale),
            required=False,
            max_length=20,
        )
        self.code: discord.ui.TextInput[CodeModal] = discord.ui.TextInput(
            label=t("code.code_label", locale),
            style=discord.TextStyle.paragraph,
            max_length=CODE_INPUT_LIMIT,
        )
        self.add_item(self.language)
        self.add_item(self.code)

    async def on_submit(self, interaction: AbbyInteraction) -> None:  # type: ignore[override]
        language = self.language.value.strip()
        if not LANGUAGE_PATTERN.fullmatch(language):
            await interaction.response.send_message(
                t("code.invalid_language", self.locale, language=language), ephemeral=True
            )
            return
        message = format_code_block(self.code.value, language)
        if len(message) > MESSAGE_LIMIT:
            await interaction.response.send_message(
                t("code.too_long", self.locale, length=len(message), max=MESSAGE_LIMIT),
                ephemeral=True,
            )
            return
        await interaction.response.send_message(message)

    async def on_error(self, interaction: AbbyInteraction, error: Exception) -> None:  # type: ignore[override]
        await handle_command_error(interaction, error)


class General(commands.Cog):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot

    @app_commands.command(
        name="ping", description=command_description("Check AbbyBot's latency.", "ping")
    )
    async def ping(self, interaction: AbbyInteraction) -> None:
        locale = await resolve_locale(interaction)
        emoji = random.choice(self.bot.settings.emojis) if self.bot.settings.emojis else "🏓"
        await interaction.response.send_message(t("ping.pinging", locale, emoji=emoji))

        latency = 0 if math.isnan(self.bot.latency) else round(self.bot.latency * 1000)
        comment = t(f"ping.comment.{rate_latency(latency).value}", locale)
        await interaction.edit_original_response(
            content=t("ping.result", locale, latency=latency, comment=comment)
        )

    @app_commands.command(
        name="help", description=command_description("Show the list of available commands.", "help")
    )
    async def help(self, interaction: AbbyInteraction) -> None:
        locale = await resolve_locale(interaction)
        embed = abby_embed(t("help.title", locale), t("help.description", locale))
        for command in sorted(self.bot.tree.get_commands(), key=lambda c: c.name):
            if not isinstance(command, app_commands.Command | app_commands.Group):
                continue  # context menus
            mark = ADMIN_MARK if is_admin_only(command) else ""
            if isinstance(command, app_commands.Group):
                for sub in command.commands:
                    embed.add_field(
                        name=f"/{sub.qualified_name}{mark}",
                        value=describe_command(sub, locale),
                        inline=False,
                    )
            else:
                embed.add_field(
                    name=f"/{command.name}{mark}",
                    value=describe_command(command, locale),
                    inline=False,
                )
        embed.set_footer(text=t("help.footer", locale))

        image_name = f"abbybot-help_{locale.value}.png"
        if not asset_exists("images", "help", image_name):
            image_name = f"abbybot-help_{DEFAULT_LOCALE.value}.png"
        image = asset_file("images", "help", image_name, filename="help.png")
        embed.set_image(url="attachment://help.png")
        await interaction.response.send_message(embed=embed, file=image)

    @app_commands.command(
        name="code",
        description=command_description("Send a code snippet nicely formatted.", "code"),
    )
    async def code(self, interaction: AbbyInteraction) -> None:
        await interaction.response.send_modal(CodeModal(await resolve_locale(interaction)))


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(General(bot))
