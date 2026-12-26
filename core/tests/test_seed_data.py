from abbybot_core.db.models import EventMessageType
from abbybot_core.i18n import Locale, messages, placeholders
from abbybot_core.seed import load_seed_file

ALLOWED_PLACEHOLDERS = {"user_mention"}


def test_event_message_types_are_valid() -> None:
    for type_value in load_seed_file("event_messages.json"):
        EventMessageType(type_value)


def test_mention_types_have_fallback_messages() -> None:
    for message_type in EventMessageType:
        if message_type.value.startswith("mention_"):
            assert f"mentions.fallback.{message_type.value}" in messages(Locale.EN)


def test_seed_messages_only_use_known_placeholders() -> None:
    for per_locale in load_seed_file("event_messages.json").values():
        for entries in per_locale.values():
            for entry in entries:
                assert placeholders(entry) <= ALLOWED_PLACEHOLDERS, entry
