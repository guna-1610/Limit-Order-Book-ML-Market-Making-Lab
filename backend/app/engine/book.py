"""A limit order book with price-time priority — the heart of the project.

Design:
  * Each side is a map  price(tick) -> FIFO queue of resting orders.
  * Bids are keyed so the *highest* price is best; asks so the *lowest* is best.
    We use SortedDict and index the correct end, giving O(log L) best-price
    access where L is the number of distinct price levels.
  * A FIFO deque at each level enforces *time* priority: the order that arrived
    first at a price fills first. Price priority (better price first) plus time
    priority at equal prices is exactly the rule real exchanges use.

Matching:
  An incoming order walks the opposite side from the best price inward, taking
  liquidity until it is filled or can no longer cross. A LIMIT remainder rests
  on the book; a MARKET remainder is discarded (nothing left to match).

Everything is integer-tick and deterministic, which is what makes the engine
unit-testable and the simulation reproducible.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from sortedcontainers import SortedDict

from app.engine.order import Order, OrderType, Side, Trade


@dataclass
class Level:
    """Aggregated view of one price level (for L2 snapshots)."""
    price: int
    qty: int
    orders: int


class OrderBook:
    def __init__(self) -> None:
        # price -> deque[Order]
        self._bids: SortedDict[int, deque[Order]] = SortedDict()
        self._asks: SortedDict[int, deque[Order]] = SortedDict()
        self._index: dict[int, tuple[Side, int]] = {}  # order_id -> (side, price)
        self.last_trade_price: int | None = None

    # ---- best prices -------------------------------------------------
    def best_bid(self) -> int | None:
        return self._bids.peekitem(-1)[0] if self._bids else None

    def best_ask(self) -> int | None:
        return self._asks.peekitem(0)[0] if self._asks else None

    def mid(self) -> float | None:
        b, a = self.best_bid(), self.best_ask()
        if b is None or a is None:
            return None
        return (b + a) / 2

    def spread(self) -> int | None:
        b, a = self.best_bid(), self.best_ask()
        return (a - b) if (b is not None and a is not None) else None

    # ---- book mutation ----------------------------------------------
    def _book(self, side: Side) -> SortedDict:
        return self._bids if side is Side.BUY else self._asks

    def _rest(self, order: Order) -> None:
        book = self._book(order.side)
        book.setdefault(order.price, deque()).append(order)
        self._index[order.order_id] = (order.side, order.price)

    def cancel(self, order_id: int) -> bool:
        """Remove a resting order. Returns True if it was found."""
        loc = self._index.pop(order_id, None)
        if loc is None:
            return False
        side, price = loc
        book = self._book(side)
        queue = book.get(price)
        if not queue:
            return False
        for i, o in enumerate(queue):
            if o.order_id == order_id:
                del queue[i]
                break
        if not queue:
            del book[price]
        return True

    def _crosses(self, taker: Order, resting_price: int) -> bool:
        if taker.type is OrderType.MARKET:
            return True
        if taker.side is Side.BUY:
            return taker.price >= resting_price
        return taker.price <= resting_price

    def submit(self, order: Order) -> list[Trade]:
        """Match an incoming order against the book; rest any limit remainder."""
        trades: list[Trade] = []
        opp = self._book(order.side.opposite)

        while order.remaining > 0 and opp:
            # best price on the opposite side
            best_price = opp.peekitem(0)[0] if order.side is Side.BUY else opp.peekitem(-1)[0]
            if not self._crosses(order, best_price):
                break
            queue = opp[best_price]
            while queue and order.remaining > 0:
                maker = queue[0]
                fill = min(order.remaining, maker.remaining)
                order.remaining -= fill
                maker.remaining -= fill
                self.last_trade_price = best_price
                trades.append(Trade(
                    price=best_price, qty=fill, ts=order.ts,
                    aggressor=order.side, maker_id=maker.order_id,
                    taker_id=order.order_id, maker_agent=maker.agent,
                    taker_agent=order.agent,
                ))
                if maker.remaining == 0:
                    queue.popleft()
                    self._index.pop(maker.order_id, None)
            if not queue:
                del opp[best_price]

        if order.remaining > 0 and order.type is OrderType.LIMIT:
            self._rest(order)
        return trades

    # ---- snapshots ---------------------------------------------------
    def depth(self, levels: int = 10) -> tuple[list[Level], list[Level]]:
        """Top-N aggregated levels per side, best first."""
        bids = [self._agg(p, self._bids[p]) for p in reversed(self._bids.keys())][:levels]
        asks = [self._agg(p, self._asks[p]) for p in self._asks.keys()][:levels]
        return bids, asks

    @staticmethod
    def _agg(price: int, queue: deque[Order]) -> Level:
        return Level(price=price, qty=sum(o.remaining for o in queue), orders=len(queue))

    def total_qty(self, side: Side) -> int:
        book = self._book(side)
        return sum(o.remaining for q in book.values() for o in q)
