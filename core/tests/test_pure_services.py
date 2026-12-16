import random

import pytest

from abbybot_core.db.models import EventMessageType
from abbybot_core.services.games import Hand, Outcome, random_hand, resolve
from abbybot_core.services.latency import LatencyRating, rate_latency
from abbybot_core.services.mentions import fill_mention, mood_for


@pytest.mark.parametrize(
    ("player", "bot", "outcome"),
    [
        (Hand.ROCK, Hand.SCISSORS, Outcome.WIN),
        (Hand.PAPER, Hand.ROCK, Outcome.WIN),
        (Hand.SCISSORS, Hand.PAPER, Outcome.WIN),
        (Hand.ROCK, Hand.PAPER, Outcome.LOSE),
        (Hand.PAPER, Hand.SCISSORS, Outcome.LOSE),
        (Hand.SCISSORS, Hand.ROCK, Outcome.LOSE),
        (Hand.ROCK, Hand.ROCK, Outcome.TIE),
        (Hand.PAPER, Hand.PAPER, Outcome.TIE),
        (Hand.SCISSORS, Hand.SCISSORS, Outcome.TIE),
    ],
)
def test_rock_paper_scissors(player: Hand, bot: Hand, outcome: Outcome) -> None:
    assert resolve(player, bot) is outcome


def test_random_hand_uses_the_given_rng() -> None:
    hands = {random_hand(random.Random(seed)) for seed in range(50)}
    assert hands == set(Hand)


@pytest.mark.parametrize(
    ("ms", "rating"),
    [
        (0, LatencyRating.FAST),
        (49.9, LatencyRating.FAST),
        (50, LatencyRating.DECENT),
        (99, LatencyRating.DECENT),
        (100, LatencyRating.SLOW),
        (199, LatencyRating.SLOW),
        (200, LatencyRating.VERY_SLOW),
    ],
)
def test_rate_latency(ms: float, rating: LatencyRating) -> None:
    assert rate_latency(ms) is rating


@pytest.mark.parametrize(
    ("count", "mood"),
    [
        (1, EventMessageType.MENTION_NORMAL),
        (3, EventMessageType.MENTION_NORMAL),
        (4, EventMessageType.MENTION_ANGRY),
        (7, EventMessageType.MENTION_ANGRY),
        (8, EventMessageType.MENTION_FORGIVE),
    ],
)
def test_mood_for(count: int, mood: EventMessageType) -> None:
    assert mood_for(count) is mood


def test_fill_mention_ignores_other_braces() -> None:
    assert fill_mention("Hi {user_mention} {not_a_field}", "<@1>") == "Hi <@1> {not_a_field}"
