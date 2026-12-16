"""Idempotent seeding of reference data and character content.

Run after migrations::

    uv run python -m abbybot_core.seed

Running it again only inserts what is missing: nothing is duplicated, and rows added later by
other means (e.g. a future dashboard) are left untouched.
"""

import asyncio
import json
import logging
from dataclasses import dataclass, field
from importlib.resources import files
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from abbybot_core.config import get_core_settings
from abbybot_core.db import Database
from abbybot_core.db.models import (
    Dialogue,
    DialogueCategory,
    EventMessage,
    EventMessageType,
    Language,
)
from abbybot_core.i18n import Locale
from abbybot_core.log import configure_logging

log = logging.getLogger(__name__)

ContentTree = dict[str, dict[str, list[str]]]


@dataclass
class SeedReport:
    inserted: dict[str, int] = field(default_factory=dict)

    def add(self, table: str, count: int) -> None:
        self.inserted[table] = self.inserted.get(table, 0) + count


def load_seed_file(name: str) -> ContentTree:
    """Load and validate one of the JSON files in ``abbybot_core.seed_data``."""
    raw: Any = json.loads(files("abbybot_core.seed_data").joinpath(name).read_text("utf-8"))
    locales = {locale.value for locale in Locale}
    for group, per_locale in raw.items():
        unknown = set(per_locale) - locales
        if unknown:
            raise ValueError(f"{name}: unknown locale(s) {sorted(unknown)} in {group!r}")
        for locale, entries in per_locale.items():
            if any(not entry.strip() for entry in entries):
                raise ValueError(f"{name}: blank message in {group!r}/{locale}")
    return raw  # type: ignore[no-any-return]


async def seed_languages(session: AsyncSession, report: SeedReport) -> None:
    rows = [{"code": locale.value, "name": locale.native_name} for locale in Locale]
    stmt = insert(Language).values(rows)
    result = await session.execute(
        stmt.on_conflict_do_update(index_elements=["code"], set_={"name": stmt.excluded.name})
    )
    report.add("languages", result.rowcount)  # type: ignore[attr-defined]


async def seed_dialogues(session: AsyncSession, report: SeedReport) -> None:
    content = load_seed_file("dialogues.json")
    if content:
        result = await session.execute(
            insert(DialogueCategory)
            .values([{"slug": slug} for slug in content])
            .on_conflict_do_nothing()
        )
        report.add("dialogue_categories", result.rowcount)  # type: ignore[attr-defined]

    for category, per_locale in content.items():
        for locale, entries in per_locale.items():
            existing = set(
                await session.scalars(
                    select(Dialogue.message).where(
                        Dialogue.category == category, Dialogue.locale == locale
                    )
                )
            )
            missing = [m for m in dict.fromkeys(entries) if m not in existing]
            session.add_all(Dialogue(category=category, locale=locale, message=m) for m in missing)
            report.add("dialogues", len(missing))


async def seed_event_messages(session: AsyncSession, report: SeedReport) -> None:
    content = load_seed_file("event_messages.json")
    for type_value, per_locale in content.items():
        message_type = EventMessageType(type_value)
        for locale, entries in per_locale.items():
            existing = set(
                await session.scalars(
                    select(EventMessage.message).where(
                        EventMessage.type == message_type, EventMessage.locale == locale
                    )
                )
            )
            missing = [m for m in dict.fromkeys(entries) if m not in existing]
            session.add_all(
                EventMessage(type=message_type, locale=locale, message=m) for m in missing
            )
            report.add("event_messages", len(missing))


async def seed_all(session: AsyncSession) -> SeedReport:
    report = SeedReport()
    await seed_languages(session, report)
    await seed_dialogues(session, report)
    await seed_event_messages(session, report)
    await session.flush()
    return report


async def _main() -> None:
    settings = get_core_settings()
    configure_logging(settings.log_level)
    database = Database.connect(settings.database_url, echo=settings.database_echo)
    try:
        async with database.session() as session:
            report = await seed_all(session)
    finally:
        await database.dispose()
    for table, count in report.inserted.items():
        log.info("%-20s %d row(s) inserted/updated", table, count)


if __name__ == "__main__":
    asyncio.run(_main())
