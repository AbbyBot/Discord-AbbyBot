"""Latency rating used by ``/ping`` (pure logic)."""

from enum import StrEnum


class LatencyRating(StrEnum):
    """Matches the ``ping.comment.*`` translation keys."""

    FAST = "fast"
    DECENT = "decent"
    SLOW = "slow"
    VERY_SLOW = "very_slow"


def rate_latency(milliseconds: float) -> LatencyRating:
    if milliseconds < 50:
        return LatencyRating.FAST
    if milliseconds < 100:
        return LatencyRating.DECENT
    if milliseconds < 200:
        return LatencyRating.SLOW
    return LatencyRating.VERY_SLOW
