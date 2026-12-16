"""Reusable interactive components."""

import discord

from abbybot_bot.ui.context import AbbyInteraction
from abbybot_core.i18n import Locale, t


class ConfirmView(discord.ui.View):
    """Confirm / Cancel buttons that only the given user can press.

    After ``await view.wait()``, ``view.confirmed`` is ``True``, ``False`` or ``None`` (timeout).
    """

    def __init__(self, *, user_id: int, locale: Locale, timeout: float = 60.0) -> None:
        super().__init__(timeout=timeout)
        self.user_id = user_id
        self.confirmed: bool | None = None

        confirm: discord.ui.Button[ConfirmView] = discord.ui.Button(
            label=t("ui.confirm", locale), style=discord.ButtonStyle.danger
        )
        cancel: discord.ui.Button[ConfirmView] = discord.ui.Button(
            label=t("ui.cancel", locale), style=discord.ButtonStyle.secondary
        )
        confirm.callback = self._make_callback(True)  # type: ignore[method-assign]
        cancel.callback = self._make_callback(False)  # type: ignore[method-assign]
        self.add_item(confirm)
        self.add_item(cancel)

    def _make_callback(self, value: bool):  # type: ignore[no-untyped-def]
        async def callback(interaction: AbbyInteraction) -> None:
            self.confirmed = value
            await interaction.response.defer()
            self.stop()

        return callback

    async def interaction_check(self, interaction: AbbyInteraction) -> bool:  # type: ignore[override]
        return interaction.user.id == self.user_id
