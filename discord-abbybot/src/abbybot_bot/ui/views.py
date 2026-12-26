"""Reusable interactive components."""

import contextlib
from typing import Any, Self

import discord

from abbybot_bot.ui.context import AbbyInteraction
from abbybot_bot.ui.errors import handle_command_error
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


class ResultsView(discord.ui.View):
    """A menu to switch between search results. Only for whoever searched."""

    def __init__(
        self,
        labels: list[str],
        embeds: list[discord.Embed],
        *,
        user_id: int,
        locale: Locale,
        timeout: float = 180.0,
    ) -> None:
        super().__init__(timeout=timeout)
        self.user_id = user_id
        self.message: discord.Message | None = None
        self._embeds = embeds
        self._menu: discord.ui.Select[Self] = discord.ui.Select(
            placeholder=t("ui.other_results", locale),
            options=[
                discord.SelectOption(label=label[:100], value=str(index), default=index == 0)
                for index, label in enumerate(labels[:25])
            ],
        )
        self._menu.callback = self._choose  # type: ignore[assignment, method-assign]
        self.add_item(self._menu)

    @classmethod
    async def show(
        cls,
        interaction: AbbyInteraction,
        labels: list[str],
        embeds: list[discord.Embed],
        locale: Locale,
    ) -> None:
        """Answer a deferred interaction with the first result, and the menu if there are more."""
        if len(embeds) == 1:
            await interaction.followup.send(embed=embeds[0])
            return
        view = cls(labels, embeds, user_id=interaction.user.id, locale=locale)
        view.message = await interaction.followup.send(embed=embeds[0], view=view, wait=True)

    async def _choose(self, interaction: AbbyInteraction) -> None:
        chosen = int(self._menu.values[0])
        for index, option in enumerate(self._menu.options):
            option.default = index == chosen
        await interaction.response.edit_message(embed=self._embeds[chosen], view=self)

    async def interaction_check(self, interaction: AbbyInteraction) -> bool:  # type: ignore[override]
        if interaction.user.id == self.user_id:
            return True
        # Without an answer, Discord would tell them that the interaction failed.
        await interaction.response.defer()
        return False

    async def on_timeout(self) -> None:
        if self.message is not None:
            with contextlib.suppress(discord.HTTPException):  # deleted meanwhile
                await self.message.edit(view=None)

    async def on_error(  # type: ignore[override]
        self, interaction: AbbyInteraction, error: Exception, item: discord.ui.Item[Any]
    ) -> None:
        await handle_command_error(interaction, error)
