"""Core domain types for the matching engine.

Prices are stored as integer 'ticks' rather than floats. This is how real
matching engines work: floating-point prices invite rounding bugs where two
orders that should match at the same price differ by 1e-12. One tick = one
minimum price increment; convert to currency only at the display layer.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from enum import Enum


class Side(str, Enum):
    BUY = "BUY"
    SELL = "SELL"

    @property
    def opposite(self) -> "Side":
        return Side.SELL if self is Side.BUY else Side.BUY


class OrderType(str, Enum):
    LIMIT = "LIMIT"    # rest on the book if not immediately marketable
    MARKET = "MARKET"  # take liquidity at any price until filled


# Monotonic ids so time-priority is unambiguous even within the same tick.
_seq = itertools.count(1)


@dataclass
class Order:
    side: Side
    qty: int
    type: OrderType = OrderType.LIMIT
    price: int | None = None          # in ticks; None for market orders
    order_id: int = field(default_factory=lambda: next(_seq))
    ts: int = 0                       # logical time of arrival
    agent: str = "flow"               # who submitted it (e.g. "mm", "flow")
    remaining: int = field(init=False)

    def __post_init__(self) -> None:
        self.remaining = self.qty
        if self.type is OrderType.LIMIT and self.price is None:
            raise ValueError("limit order requires a price")


@dataclass
class Trade:
    price: int
    qty: int
    ts: int
    aggressor: Side          # side of the incoming (taking) order
    maker_id: int            # resting order that provided liquidity
    taker_id: int            # incoming order that took it
    maker_agent: str
    taker_agent: str
