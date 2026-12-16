import logging

import pytest

from abbybot_core.i18n import DEFAULT_LOCALE, Locale, messages, placeholders, t


@pytest.mark.parametrize("locale", [loc for loc in Locale if loc is not DEFAULT_LOCALE])
def test_every_locale_has_the_same_keys(locale: Locale) -> None:
    reference = set(messages(DEFAULT_LOCALE))
    keys = set(messages(locale))
    assert keys - reference == set(), "keys that do not exist in English"
    assert reference - keys == set(), "keys missing a translation"


@pytest.mark.parametrize("locale", [loc for loc in Locale if loc is not DEFAULT_LOCALE])
def test_translations_use_the_same_placeholders(locale: Locale) -> None:
    reference = messages(DEFAULT_LOCALE)
    for key, template in messages(locale).items():
        assert placeholders(template) == placeholders(reference[key]), key


def test_translates_and_formats() -> None:
    assert t("ping.pinging", Locale.ES, emoji="X") == "Haciendo ping... X"
    assert t("ping.pinging", "en", emoji="X") == "Pinging... X"


def test_defaults_to_english() -> None:
    assert t("help.title") == "Help"
    assert t("help.title", None) == "Help"
    assert t("help.title", "fr") == "Help"


def test_unknown_key_returns_the_key(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.ERROR):
        assert t("does.not.exist", Locale.ES) == "does.not.exist"
    assert "does.not.exist" in caplog.text


def test_missing_placeholder_value_returns_template() -> None:
    assert t("ping.pinging", Locale.EN) == "Pinging... {emoji}"


def test_locale_parse() -> None:
    assert Locale.parse("es") is Locale.ES
    assert Locale.parse("xx") is DEFAULT_LOCALE
    assert Locale.parse(None) is DEFAULT_LOCALE
