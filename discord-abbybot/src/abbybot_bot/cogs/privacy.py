"""/privacy: users decide whether AbbyBot stores anything about them (participation is opt-out)."""

from discord import app_commands
from discord.ext import commands

from abbybot_bot.bot import AbbyBot
from abbybot_bot.ui import AbbyInteraction, command_description, resolve_locale
from abbybot_bot.ui.views import ConfirmView
from abbybot_core.i18n import t


@app_commands.allowed_contexts(guilds=True, dms=True, private_channels=False)
class Privacy(
    commands.GroupCog,
    group_name="privacy",
    group_description=command_description("Manage what AbbyBot stores about you.", "privacy"),
):
    def __init__(self, bot: AbbyBot) -> None:
        self.bot = bot
        super().__init__()

    @app_commands.command(
        name="status",
        description=command_description(
            "See whether you participate in AbbyBot.", "privacy_status"
        ),
    )
    async def status(self, interaction: AbbyInteraction) -> None:
        locale = await resolve_locale(interaction)
        participates = await self.bot.services.users.participates(interaction.user.id)
        key = "privacy.status_in" if participates else "privacy.status_out"
        await interaction.response.send_message(t(key, locale), ephemeral=True)

    @app_commands.command(
        name="opt_out",
        description=command_description(
            "Stop participating: AbbyBot erases your data and ignores you.", "privacy_opt_out"
        ),
    )
    async def opt_out(self, interaction: AbbyInteraction) -> None:
        locale = await resolve_locale(interaction)
        users = self.bot.services.users
        if not await users.participates(interaction.user.id):
            await interaction.response.send_message(
                t("privacy.already_out", locale), ephemeral=True
            )
            return

        view = ConfirmView(user_id=interaction.user.id, locale=locale)
        await interaction.response.send_message(
            t("privacy.confirm_opt_out", locale), view=view, ephemeral=True
        )
        await view.wait()
        if view.confirmed:
            await users.opt_out(interaction.user.id)
            result = t("privacy.opted_out", locale)
        else:
            result = t("privacy.cancelled", locale)
        await interaction.edit_original_response(content=result, view=None)

    @app_commands.command(
        name="opt_in",
        description=command_description("Participate in AbbyBot again.", "privacy_opt_in"),
    )
    async def opt_in(self, interaction: AbbyInteraction) -> None:
        locale = await resolve_locale(interaction)
        users = self.bot.services.users
        if await users.participates(interaction.user.id):
            await interaction.response.send_message(t("privacy.already_in", locale), ephemeral=True)
            return
        await users.opt_in(interaction.user.id)
        await interaction.response.send_message(t("privacy.opted_in", locale), ephemeral=True)


async def setup(bot: AbbyBot) -> None:
    await bot.add_cog(Privacy(bot))
