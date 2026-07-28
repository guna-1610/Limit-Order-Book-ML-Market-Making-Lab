"""Market-maker interface.

A market maker continuously posts a bid and an ask, earning the spread when
both fill but taking on *inventory risk* when only one side fills and the price
then moves against the position. Every strategy here implements the same
`quote` contract, so the simulator can run any of them interchangeably and the
backtest can compare them apples-to-apples.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class MarketState:
    mid: float            # current mid (falls back to fundamental if book empty)
    best_bid: int | None
    best_ask: int | None
    inventory: int        # +long / -short, in units
    t: int                # current step
    horizon: int          # total steps in the episode
    sigma: float          # volatility estimate, ticks/step


@dataclass
class Quote:
    bid_price: int | None
    bid_size: int
    ask_price: int | None
    ask_size: int


class MarketMaker:
    name: str = "base"

    def reset(self) -> None:
        """Clear any per-episode state (inventory is tracked by the sim)."""

    def quote(self, s: MarketState) -> Quote:  # pragma: no cover - interface
        raise NotImplementedError

    # RL hooks; no-ops for rule-based agents.
    def observe(self, reward: float, next_state: MarketState, done: bool) -> None:
        pass
