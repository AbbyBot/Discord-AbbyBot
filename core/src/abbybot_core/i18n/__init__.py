"""Translations for user-facing text.

Every message AbbyBot shows to users lives in ``locales/<code>.json``. Code refers to messages by
dotted key and never hardcodes user-facing text::

    t("ping.pinging", Locale.ES, emoji="🏓")

Lookups fall back to English, and finally to the key itself, so a missing translation never
crashes a command (it is logged instead; ``tests/test_i18n.py`` catches it before release).
"""

import json
import logging
import string
from enum import StrEnum
from functools import cache
from importlib.resources import files
from typing import Any

log = logging.getLogger(__name__)


class Locale(StrEnum):
    """Languages AbbyBot speaks. Adding one = a member here + ``locales/<code>.json``."""

    EN = "en"
    ES = "es"

    @property
    def native_name(self) -> str:
        return _NATIVE_NAMES[self]

    @classmethod
    def parse(cls, value: str | None) -> "Locale":
        """Return the matching locale, or the default one for unknown/empty values."""
        try:
            return cls(value) if value else DEFAULT_LOCALE
        except ValueError:
            return DEFAULT_LOCALE


_NATIVE_NAMES = {Locale.EN: "English", Locale.ES: "Español"}
DEFAULT_LOCALE = Locale.EN


def _flatten(tree: dict[str, Any], prefix: str = "") -> dict[str, str]:
    flat: dict[str, str] = {}
    for key, value in tree.items():
        full_key = f"{prefix}{key}"
        if isinstance(value, dict):
            flat.update(_flatten(value, f"{full_key}."))
        elif isinstance(value, str):
            flat[full_key] = value
        else:
            raise TypeError(f"Translation {full_key!r} must be a string or an object")
    return flat


@cache
def messages(locale: Locale) -> dict[str, str]:
    """All messages of a locale, keyed by dotted path."""
    resource = files(__package__).joinpath("locales", f"{locale.value}.json")
    return _flatten(json.loads(resource.read_text(encoding="utf-8")))


def placeholders(template: str) -> set[str]:
    """Names of the ``{placeholders}`` used by a message template."""
    return {name for _, name, _, _ in string.Formatter().parse(template) if name}


def t(key: str, locale: Locale | str | None = None, /, **kwargs: Any) -> str:
    """Translate ``key`` into ``locale`` (default: English) and fill in its placeholders."""
    resolved = locale if isinstance(locale, Locale) else Locale.parse(locale)
    template = messages(resolved).get(key)
    if template is None and resolved is not DEFAULT_LOCALE:
        log.warning("Missing translation %r for locale %s", key, resolved.value)
        template = messages(DEFAULT_LOCALE).get(key)
    if template is None:
        log.error("Unknown translation key %r", key)
        return key
    try:
        return template.format(**kwargs)
    except (KeyError, IndexError):
        log.exception("Missing placeholder values for translation %r", key)
        return template


__all__ = ["DEFAULT_LOCALE", "Locale", "messages", "placeholders", "t"]
