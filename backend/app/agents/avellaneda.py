"""Avellaneda–Stoikov market maker — the model-based benchmark.

The canonical academic MM model (Avellaneda & Stoikov, 2008). Two ideas:

1. Reservation price — instead of quoting around the mid, quote around a price
   shifted by inventory:
        r = s − q · γ · σ² · (T − t)
   If the maker is long (q > 0) it shifts r *down*, making its ask more
   competitive and its bid less so, so it naturally sheds inventory. This is
   the inventory-risk control the naive agent lacks.

2. Optimal spread — the total quoted spread widens with risk aversion γ,
   volatility σ², and remaining time, and tightens with order-flow intensity k:
        δ = γ · σ² · (T − t) + (2/γ) · ln(1 + γ/k)

Quotes are r ± δ/2, rounded to ticks.
"""
from __future__ import annotations

import math

from app.agents.base import MarketMaker, MarketState, Quote


class AvellanedaStoikov(MarketMaker):
    name = "avellaneda_stoikov"

    def __init__(self, gamma: float = 0.35, k: float = 1.5, size: int = 1,
                 min_half_spread: int = 2) -> None:
        self.gamma = gamma          # inventory risk aversion
        self.k = k                  # order-flow intensity
        self.size = size
        self.min_half_spread = min_half_spread

    def quote(self, s: MarketState) -> Quote:
        tau = max((s.horizon - s.t) / s.horizon, 1e-6)   # normalised time left
        var = s.sigma ** 2
        # reservation price: skew away from inventory
        r = s.mid - s.inventory * self.gamma * var * tau
        # optimal total spread
        delta = self.gamma * var * tau + (2.0 / self.gamma) * math.log(1 + self.gamma / self.k)
        half = max(self.min_half_spread, delta / 2.0)
        return Quote(
            bid_price=round(r - half), bid_size=self.size,
            ask_price=round(r + half), ask_size=self.size,
        )
