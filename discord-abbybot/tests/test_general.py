import pytest
from discord import app_commands

from abbybot_bot.cogs.general import LANGUAGE_PATTERN, format_code_block
from abbybot_bot.ui.assets import asset_exists
from abbybot_bot.ui.errors import classify
from abbybot_core.errors import UserOptedOutError
from abbybot_core.i18n import Locale


def test_format_code_block() -> None:
    assert format_code_block("print(1)", "python") == "```python\nprint(1)\n```"


def test_format_code_block_neutralizes_fences() -> None:
    block = format_code_block("a ``` b")
    assert block.count("```") == 2  # only the wrapper's own fences remain


@pytest.mark.parametrize("language", ["", "python", "c++", "c#", "objective-c"])
def test_valid_languages(language: str) -> None:
    assert LANGUAGE_PATTERN.fullmatch(language)


@pytest.mark.parametrize("language", ["py thon", "js\n", "<script>", "x" * 21])
def test_invalid_languages(language: str) -> None:
    assert not LANGUAGE_PATTERN.fullmatch(language)


@pytest.mark.parametrize("locale", list(Locale))
def test_help_image_exists_for_every_locale(locale: Locale) -> None:
    assert asset_exists("images", "help", f"abbybot-help_{locale.value}.png")


def test_opted_out_errors_are_expected() -> None:
    wrapped = app_commands.CommandInvokeError.__new__(app_commands.CommandInvokeError)
    wrapped.original = UserOptedOutError(1)
    assert classify(wrapped).key == "errors.opted_out"
    assert classify(UserOptedOutError(1)).expected is True
