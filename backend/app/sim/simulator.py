"""The market simulator — runs one episode of a maker against the flow.

Each step:
  1. advance the fundamental price;
  2. cancel the maker's previous quotes, ask it for new ones, place them;
  3. run the flow generator (background liquidity + informed market orders),
     which may fill the maker's quotes;
  4. book the maker's fills into inventory and cash;
  5. mark the position to market and compute the RL reward;
  6. record a replay frame (subsampled) for the UI.

Mark-to-market PnL = cash + inventory · mid. The reward given to a learning
agent is the change in that PnL minus a quadratic inventory penalty, so it is
paid for capturing spread but charged for carrying risk.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.agents.base import MarketMaker, MarketState, Quote
from app.engine.book import OrderBook
from app.engine.order import Order, OrderType, Side
from app.sim.flow import FlowGenerator


@dataclass
class Frame:
    t: int
    fundamental: float
    mid: float | None
    best_bid: int | None
    best_ask: int | None
    mm_bid: int | None
    mm_ask: int | None
    inventory: int
    cash: float
    pnl: float
    bids: list[list[int]]        # [[price, qty], ...] top levels
    asks: list[list[int]]
    trades: int                  # trades this step
    mm_fills: int                # maker fills this step


@dataclass
class EpisodeResult:
    strategy: str
    pnl_curve: list[float]
    inventory_curve: list[int]
    frames: list[Frame]
    fills: int
    volume: int
    final_pnl: float
    steps: int
    extras: dict = field(default_factory=dict)


class Simulator:
    def __init__(self, *, horizon: int = 1000, start_price: int = 10000,
                 inventory_penalty: float = 0.01, frame_cap: int = 300,
                 flow: FlowGenerator | None = None) -> None:
        self.horizon = horizon
        self.start_price = start_price
        self.inventory_penalty = inventory_penalty
        self.frame_cap = frame_cap
        self.flow = flow or FlowGenerator()

    def run(self, maker: MarketMaker, *, record: bool = True) -> EpisodeResult:
        book = OrderBook()
        maker.reset()
        fundamental = float(self.start_price)
        inventory, cash, prev_pnl = 0, 0.0, 0.0
        fills = volume = 0
        pnl_curve: list[float] = []
        inv_curve: list[int] = []
        frames: list[Frame] = []
        mm_ids: list[int] = []
        every = max(1, self.horizon // self.frame_cap)

        # seed a little liquidity so a mid exists on step 0
        self.flow.step(book, fundamental, 0)

        for t in range(1, self.horizon + 1):
            fundamental = self.flow.next_fundamental(fundamental)

            # 1. refresh the maker's quotes
            for oid in mm_ids:
                book.cancel(oid)
            mm_ids.clear()

            mid = book.mid() if book.mid() is not None else fundamental
            state = MarketState(
                mid=mid, best_bid=book.best_bid(), best_ask=book.best_ask(),
                inventory=inventory, t=t, horizon=self.horizon, sigma=self.flow.sigma,
            )
            q = maker.quote(state)
            mm_bid_px, mm_ask_px = self._place(book, q, t, mm_ids)

            # 2. flow trades against the book (may hit the maker)
            step_trades = self.flow_and_capture(book, fundamental, t)

            # 3. book maker fills
            step_fills = 0
            for tr in step_trades:
                if tr.maker_agent != "mm":
                    continue
                step_fills += 1
                volume += tr.qty
                if tr.aggressor is Side.BUY:      # our ask was lifted -> we sold
                    inventory -= tr.qty
                    cash += tr.price * tr.qty
                else:                              # our bid was hit -> we bought
                    inventory += tr.qty
                    cash -= tr.price * tr.qty
            fills += step_fills

            # 4. mark to market + RL reward
            mark = book.mid() if book.mid() is not None else fundamental
            pnl = cash + inventory * mark
            reward = (pnl - prev_pnl) - self.inventory_penalty * (inventory ** 2)
            prev_pnl = pnl

            next_state = MarketState(
                mid=mark, best_bid=book.best_bid(), best_ask=book.best_ask(),
                inventory=inventory, t=t + 1, horizon=self.horizon, sigma=self.flow.sigma,
            )
            maker.observe(reward, next_state, done=(t == self.horizon))

            pnl_curve.append(pnl)
            inv_curve.append(inventory)
            if record and (t % every == 0 or t == self.horizon):
                bids, asks = book.depth(8)
                frames.append(Frame(
                    t=t, fundamental=round(fundamental, 2), mid=mark,
                    best_bid=book.best_bid(), best_ask=book.best_ask(),
                    mm_bid=mm_bid_px, mm_ask=mm_ask_px,
                    inventory=inventory, cash=round(cash, 2), pnl=round(pnl, 2),
                    bids=[[l.price, l.qty] for l in bids],
                    asks=[[l.price, l.qty] for l in asks],
                    trades=len(step_trades), mm_fills=step_fills,
                ))

        return EpisodeResult(
            strategy=maker.name, pnl_curve=pnl_curve, inventory_curve=inv_curve,
            frames=frames, fills=fills, volume=volume,
            final_pnl=round(prev_pnl, 2), steps=self.horizon,
        )

    # ---- helpers ----
    def _place(self, book: OrderBook, q: Quote, t: int, mm_ids: list[int]):
        bid_px = ask_px = None
        if q.bid_price is not None and q.bid_size > 0:
            o = Order(side=Side.BUY, qty=q.bid_size, type=OrderType.LIMIT,
                      price=q.bid_price, ts=t, agent="mm")
            book.submit(o)
            mm_ids.append(o.order_id)
            bid_px = q.bid_price
        if q.ask_price is not None and q.ask_size > 0:
            o = Order(side=Side.SELL, qty=q.ask_size, type=OrderType.LIMIT,
                      price=q.ask_price, ts=t, agent="mm")
            book.submit(o)
            mm_ids.append(o.order_id)
            ask_px = q.ask_price
        return bid_px, ask_px

    def flow_and_capture(self, book: OrderBook, fundamental: float, t: int):
        """Run the flow step and capture the trades it generates."""
        captured = []
        orig = book.submit

        def wrapped(order: Order):
            trades = orig(order)
            captured.extend(trades)
            return trades

        book.submit = wrapped                     # type: ignore
        try:
            self.flow.step(book, fundamental, t)
        finally:
            book.submit = orig                     # type: ignore
        return captured
