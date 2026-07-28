"""Naive fixed-spread maker — the baseline.

Posts a symmetric quote a fixed half-spread around the mid, with no regard for
inventory. It captures spread in calm markets but has no defence against
accumulating a large one-sided position, so a trending market can hand it a
large loss. It exists to show what the smarter agents improve upon.
"""
from __future__ import annotations

from app.agents.base import MarketMaker, MarketState, Quote


class NaiveMaker(MarketMaker):
    name = "naive"

    def __init__(self, half_spread: int = 2, size: int = 1) -> None:
        self.half_spread = half_spread
        self.size = size

    def quote(self, s: MarketState) -> Quote:
        mid = round(s.mid)
        return Quote(
            bid_price=mid - self.half_spread, bid_size=self.size,
            ask_price=mid + self.half_spread, ask_size=self.size,
        )
