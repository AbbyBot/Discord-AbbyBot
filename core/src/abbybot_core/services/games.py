"""Rock, paper, scissors rules (pure logic, no I/O)."""

import random
from enum import StrEnum


class Hand(StrEnum):
    ROCK = "rock"
    PAPER = "paper"
    SCISSORS = "scissors"


class Outcome(StrEnum):
    """Result from the player's point of view."""

    WIN = "win"
    LOSE = "lose"
    TIE = "tie"


# Each hand beats the hand it maps to.
BEATS: dict[Hand, Hand] = {
    Hand.ROCK: Hand.SCISSORS,
    Hand.PAPER: Hand.ROCK,
    Hand.SCISSORS: Hand.PAPER,
}


def resolve(player: Hand, bot: Hand) -> Outcome:
    if player is bot:
        return Outcome.TIE
    return Outcome.WIN if BEATS[player] is bot else Outcome.LOSE


def random_hand(rng: random.Random | None = None) -> Hand:
    return (rng or random).choice(list(Hand))
