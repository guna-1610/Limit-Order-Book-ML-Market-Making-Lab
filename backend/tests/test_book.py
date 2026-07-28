"""Matching-engine correctness tests.

These pin down the exchange rules the engine must obey: price priority, time
priority (FIFO) at equal prices, partial fills, multi-level sweeps, market
orders, and cancellation. If any of these break, the simulation and every
agent result built on top are meaningless — so these run in CI.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.engine.book import OrderBook
from app.engine.order import Order, OrderType, Side


def limit(side, price, qty, agent="flow"):
    return Order(side=side, qty=qty, type=OrderType.LIMIT, price=price, agent=agent)


def market(side, qty, agent="flow"):
    return Order(side=side, qty=qty, type=OrderType.MARKET, agent=agent)


def test_resting_orders_set_best_prices():
    b = OrderBook()
    b.submit(limit(Side.BUY, 100, 5))
    b.submit(limit(Side.SELL, 102, 5))
    assert b.best_bid() == 100
    assert b.best_ask() == 102
    assert b.mid() == 101
    assert b.spread() == 2


def test_no_cross_no_trade():
    b = OrderBook()
    b.submit(limit(Side.BUY, 100, 5))
    trades = b.submit(limit(Side.SELL, 101, 5))  # above best bid, rests
    assert trades == []
    assert b.best_ask() == 101


def test_crossing_limit_matches():
    b = OrderBook()
    b.submit(limit(Side.SELL, 100, 5))
    trades = b.submit(limit(Side.BUY, 100, 3))
    assert len(trades) == 1
    assert trades[0].price == 100 and trades[0].qty == 3
    # 2 left resting on the ask
    _, asks = b.depth()
    assert asks[0].qty == 2


def test_price_priority():
    """A buy market order fills the lowest ask first."""
    b = OrderBook()
    b.submit(limit(Side.SELL, 101, 5))
    b.submit(limit(Side.SELL, 100, 5))   # better (lower) ask
    trades = b.submit(market(Side.BUY, 4))
    assert trades[0].price == 100        # took the better price first


def test_time_priority_fifo():
    """At equal price, the earlier order fills first."""
    b = OrderBook()
    first = limit(Side.SELL, 100, 5)
    second = limit(Side.SELL, 100, 5)
    b.submit(first)
    b.submit(second)
    trades = b.submit(market(Side.BUY, 5))
    assert trades[0].maker_id == first.order_id   # FIFO: first in, first filled


def test_multi_level_sweep():
    """A large taker walks multiple price levels."""
    b = OrderBook()
    b.submit(limit(Side.SELL, 100, 3))
    b.submit(limit(Side.SELL, 101, 3))
    b.submit(limit(Side.SELL, 102, 3))
    trades = b.submit(market(Side.BUY, 7))
    filled = sum(t.qty for t in trades)
    assert filled == 7
    assert [t.price for t in trades] == [100, 101, 102]
    assert [t.qty for t in trades] == [3, 3, 1]   # 1 left at 102


def test_partial_fill_rests_remainder():
    b = OrderBook()
    b.submit(limit(Side.SELL, 100, 2))
    b.submit(limit(Side.BUY, 100, 5))    # buys 2, 3 remain as a resting bid
    assert b.best_bid() == 100
    bids, _ = b.depth()
    assert bids[0].qty == 3


def test_market_order_no_liquidity_discarded():
    b = OrderBook()
    trades = b.submit(market(Side.BUY, 5))  # empty book
    assert trades == []
    assert b.best_bid() is None


def test_cancel_removes_liquidity():
    b = OrderBook()
    o = limit(Side.BUY, 100, 5)
    b.submit(o)
    assert b.cancel(o.order_id) is True
    assert b.best_bid() is None
    assert b.cancel(o.order_id) is False    # already gone


def test_agent_attribution_on_trade():
    b = OrderBook()
    b.submit(limit(Side.SELL, 100, 5, agent="mm"))
    trades = b.submit(market(Side.BUY, 5, agent="flow"))
    assert trades[0].maker_agent == "mm"
    assert trades[0].taker_agent == "flow"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    passed = 0
    for fn in fns:
        fn()
        print(f"  ✓ {fn.__name__}")
        passed += 1
    print(f"\n{passed}/{len(fns)} matching-engine tests passed")
