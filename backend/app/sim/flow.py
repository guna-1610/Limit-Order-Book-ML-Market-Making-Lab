"""Stochastic order-flow generator (a 'zero-intelligence' market).

Produces the background market the maker trades against:

  * a fundamental price on a random walk (optionally with drift for trends);
  * background limit orders around the fundamental that populate the book so a
    mid and spread always exist;
  * market orders that consume liquidity — and, crucially, are *informed*: when
    the fundamental has been rising, buy market orders are more likely. That
    correlation is what creates adverse selection — the maker's bid keeps
    getting filled right before the price falls — so inventory management
    actually matters. Without it, market making would be free money.

It also cancels stale background orders so the book stays bounded.
"""
from __future__ import annotations

from collections import deque

import numpy as np

from app.engine.book import OrderBook
from app.engine.order import Order, OrderType, Side


class FlowGenerator:
    def __init__(self, *, sigma: float = 2.0, drift: float = 0.0,
                 p_market: float = 0.35, informed: float = 0.6,
                 bg_orders_per_step: int = 3, bg_max_offset: int = 8,
                 bg_lifetime: int = 40, seed: int = 0) -> None:
        self.sigma = sigma
        self.drift = drift
        self.p_market = p_market          # P(event is a market order)
        self.informed = informed          # how strongly flow follows the trend
        self.bg_orders_per_step = bg_orders_per_step
        self.bg_max_offset = bg_max_offset
        self.bg_lifetime = bg_lifetime
        self.rng = np.random.default_rng(seed)
        self._bg: deque[tuple[int, int]] = deque()   # (expiry_step, order_id)
        self._last_df = 0.0

    def step(self, book: OrderBook, fundamental: float, t: int) -> None:
        # expire old background liquidity
        while self._bg and self._bg[0][0] <= t:
            _, oid = self._bg.popleft()
            book.cancel(oid)

        f_tick = round(fundamental)

        # background limit orders around the fundamental (both sides)
        for _ in range(self.bg_orders_per_step):
            side = Side.BUY if self.rng.random() < 0.5 else Side.SELL
            offset = 1 + int(self.rng.exponential(self.bg_max_offset / 2))
            offset = min(offset, self.bg_max_offset)
            price = f_tick - offset if side is Side.BUY else f_tick + offset
            o = Order(side=side, qty=int(self.rng.integers(1, 4)),
                      type=OrderType.LIMIT, price=price, ts=t, agent="flow")
            book.submit(o)
            self._bg.append((t + self.bg_lifetime, o.order_id))

        # market orders — informed by recent fundamental change
        if self.rng.random() < self.p_market:
            trend = np.tanh(self._last_df / max(self.sigma, 1e-6))
            p_buy = 0.5 + self.informed * 0.5 * trend
            side = Side.BUY if self.rng.random() < p_buy else Side.SELL
            qty = int(self.rng.integers(1, 4))
            book.submit(Order(side=side, qty=qty, type=OrderType.MARKET,
                              ts=t, agent="flow"))

    def next_fundamental(self, fundamental: float) -> float:
        df = self.drift + self.sigma * self.rng.standard_normal()
        self._last_df = df
        return fundamental + df
