from itertools import islice, pairwise
from types import SimpleNamespace
from typing import Any

from abbybot_bot.activities import ACTIVITIES, shuffled_activities
from abbybot_bot.cogs.presence import Presence

ALL = [(kind, name) for kind, names in ACTIVITIES.items() for name in names]


def test_the_list_has_no_mistakes() -> None:
    assert len(set(ALL)) == len(ALL)
    for _, name in ALL:
        assert name.strip() == name and 0 < len(name) <= 128  # Discord's limit


def test_everything_is_shown_before_repeating() -> None:
    for _ in range(20):
        shown = [(a.type, a.name) for a in islice(shuffled_activities(), len(ALL) * 3)]
        for start in range(0, len(shown), len(ALL)):
            assert set(shown[start : start + len(ALL)]) == set(ALL)
        assert all(a != b for a, b in pairwise(shown))


async def test_a_failed_change_does_not_stop_the_rotation() -> None:
    announced: list[Any] = []

    async def change_presence(*, activity: Any) -> None:
        announced.append(activity)
        if len(announced) == 1:
            raise ConnectionResetError

    bot: Any = SimpleNamespace(change_presence=change_presence, activity=None)
    cog = Presence(bot)
    await cog.rotate.coro(cog)
    await cog.rotate.coro(cog)
    assert len(announced) == 2 and announced[0] is not announced[1]
    assert bot.activity is announced[1]  # kept when Discord reconnects
