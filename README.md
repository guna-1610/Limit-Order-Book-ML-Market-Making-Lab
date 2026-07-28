# Limit Order Book — Market Making Lab

A from-scratch **limit order book matching engine**, an **informed order-flow simulator**, and three **market-making agents** — including a reinforcement-learning agent — that quote against it. Run a market in the browser and replay it tick by tick: the order book on one side, the agent's inventory and P&L on the other, updating on every fill. Then backtest the strategies across identical markets to see which one actually controls risk.

![Trading terminal](docs/lob_terminal.png)

---

## Why this project

Market making is a clean, honest test of both **systems engineering** and **applied ML**:

- The matching engine is a real data-structures problem — price-time priority, O(log L) best-price access, FIFO queues, partial fills, multi-level sweeps.
- The agent is a real sequential-decision problem under uncertainty — quote a spread to capture edge, but skew and shrink it to avoid drowning in inventory when the market trends against you.

The headline result is deliberately **not** "my RL agent wins everything." It's a nuanced, defensible tradeoff (see [Results](#results)): the model-based agent is best in calm markets, and the learned agent earns its keep in trending markets where the naive baseline blows up.

---

## Architecture

```
                    ┌──────────────────────────────────────────────┐
   Browser (UI)     │  index.html — order-book ladder, price/inv/    │
                    │  P&L canvases, deterministic replay, backtest  │
                    └───────────────┬────────────────────────────────┘
                                    │ JSON over HTTP
                    ┌───────────────▼────────────────────────────────┐
   FastAPI          │  /api/simulate   /api/backtest   /api/strategies│
                    └───────────────┬────────────────────────────────┘
                                    │
        ┌───────────────────────────┼───────────────────────────┐
        ▼                           ▼                           ▼
  ┌───────────┐              ┌─────────────┐            ┌──────────────┐
  │  Engine   │              │  Simulator  │            │    Agents    │
  │  OrderBook│◄─────────────│  runs 1 episode,          │  naive        │
  │  price-time              │  records replay frames,   │  Avellaneda–  │
  │  priority │              │  marks P&L, gives reward  │  Stoikov      │
  └───────────┘              └──────┬──────┘            │  RL Q-learning│
                                    │                   └──────────────┘
                             ┌──────▼──────┐
                             │ FlowGenerator│  random-walk fundamental +
                             │ informed flow│  background liquidity + informed
                             └─────────────┘  market orders (adverse selection)
```

**Design decision — deterministic replay.** The backend computes a whole episode and returns a series of frames; the UI replays them with a scrubber and speed control. Same seed → same market, every time. This is far more reproducible (and less fragile) than streaming a live simulation over a socket, and it makes every screenshot and metric repeatable.

---

## The matching engine

The core is `app/engine/book.py`. It obeys the same rules a real exchange does:

- **Price priority** — a taker fills against the best price first (highest bid / lowest ask).
- **Time priority (FIFO)** — at equal prices, the order that arrived first fills first.
- **Integer-tick prices** — prices are integer ticks, not floats. Real engines do this because floating-point prices invite rounding bugs where two orders that should match differ by 1e-12. Currency conversion happens only at the display layer (`tick_size = 0.01`).
- **Efficient structure** — each side is a `SortedDict` mapping price → FIFO `deque` of orders, giving O(log L) access to the best level plus O(1) queue operations.

It supports limit and market orders, partial fills, multi-level sweeps, cancellation, and L2 depth snapshots. All of this is pinned down by unit tests in `tests/test_book.py` (10 tests) — if any exchange rule breaks, everything built on top is meaningless, so these run in CI.

---

## The agents

All three implement the same `quote(state) -> Quote` interface, so the simulator runs them interchangeably.

**1. Naive fixed-spread** (`naive.py`) — posts a symmetric quote a constant half-spread around the mid, ignoring inventory. Captures spread in calm markets; has no defence against accumulating a one-sided position. The baseline.

**2. Avellaneda–Stoikov** (`avellaneda.py`) — the canonical model-based market maker. Two ideas:
- *Reservation price*: quote around `r = mid − q·γ·σ²·(T−t)` instead of the mid. When inventory `q` is long, `r` shifts down, making the ask more competitive and shedding risk. This is the inventory control the naive agent lacks.
- *Optimal spread*: `δ = γ·σ²·(T−t) + (2/γ)·ln(1 + γ/k)`, widening with risk aversion, volatility, and time.

**3. RL market maker** (`rl.py`) — tabular Q-learning that *learns* a quoting policy by trial and error:
- **State** — (inventory bucket, time bucket), 84 states.
- **Action** — a (half-spread, centre-shift) pair from a discrete grid, 35 actions. The centre-shift is how it learns to lean against inventory.
- **Reward** — `ΔPnL − penalty·inventory²`, so it's paid for capturing spread but charged for carrying risk.

Tabular Q-learning is deliberate: it trains in seconds on CPU, the learned policy is fully inspectable, and it avoids the reproducibility headaches of deep RL. The state/action interface is exactly what a DQN would consume, so swapping one in is a drop-in change (see [Extensions](#extensions)).

---

## Adverse selection (why market making isn't free money)

The flow generator (`app/sim/flow.py`) makes market orders **informed**: when the fundamental has been rising, buy market orders become more likely. So the maker's bid keeps getting hit right before the price climbs further — classic adverse selection. Without this, market making would be a trivial win and inventory control wouldn't matter. With it, the whole problem becomes real.

---

## Results

Averaged over **40 independent episodes per strategy**, every strategy seeing the **same** set of markets. PnL is in ticks.

### Calm market (σ = 0.6, no trend)

| Strategy | PnL | Sharpe | Max DD | Mean \|inv\| | Max \|inv\| |
|---|--:|--:|--:|--:|--:|
| Naive fixed-spread | −4.5 | −0.03 | 35.0 | 1.7 | 3.2 |
| **Avellaneda–Stoikov** | **−1.1** | **−0.02** | **18.9** | **0.9** | **1.8** |
| RL (Q-learning) | −19.0 | −0.25 | 123.3 | 6.7 | 8.1 |

In calm markets the disciplined model-based agent wins — tightest inventory, flattest P&L. The RL agent is deliberately not tuned to win here, and it doesn't.

### Trending market (σ = 0.7, drift = 0.15)

| Strategy | PnL | Sharpe | Max DD | Mean \|inv\| | Max \|inv\| |
|---|--:|--:|--:|--:|--:|
| Naive fixed-spread | −2075.2 | −6.42 | 2096.8 | 16.6 | 33.1 |
| Avellaneda–Stoikov | −649.2 | −5.96 | 661.9 | 5.1 | 13.8 |
| **RL (Q-learning)** | **+683.6** | **+7.52** | **43.9** | 6.2 | **8.2** |

When the market trends, the naive maker is run over — its inventory piles to ~33 units and it loses ~2,075. Avellaneda–Stoikov cuts the loss ~70% by skewing against inventory. The **RL agent turns a profit** with the tightest inventory of all: it learned to lean hard against its position and refuse to accumulate a losing one.

**The lesson the project demonstrates: in market making, inventory-risk management dominates, and it matters most exactly when the market moves.**

Reproduce with:
```bash
cd backend && python scripts/benchmark.py --sigma 0.7 --drift 0.15
```

---

## Quickstart

```bash
# 1. install
pip install -r backend/requirements.txt

# 2. train the RL policy (writes backend/data/rl_qtable.pkl, ~30s)
cd backend && python scripts/train_rl.py --episodes 600

# 3. run the app
uvicorn app.main:app --port 8000
# open http://localhost:8000
```

Or with Make: `make install && make train && make run`
Or with Docker: `docker compose up --build` (trains the policy during the image build).

A pre-trained `rl_qtable.pkl` is included, so you can skip step 2 and go straight to `make run`.

---

## API

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/health` | liveness + whether the RL policy is loaded |
| GET | `/api/strategies` | available makers + descriptions |
| POST | `/api/simulate` | run one episode → replay frames + metrics |
| POST | `/api/backtest` | average metrics across N episodes per strategy |

```bash
curl -X POST localhost:8000/api/simulate -H 'Content-Type: application/json' \
  -d '{"strategy":"rl_qlearning","sigma":0.7,"drift":0.15,"seed":7}'
```

---

## Tests

```bash
cd backend
python tests/test_book.py      # 10 matching-engine rule tests
python tests/test_metrics.py   #  4 performance-metric tests
```

---

## Project layout

```
lob-market-maker/
├── backend/
│   ├── app/
│   │   ├── engine/     order.py (types), book.py (matching engine)
│   │   ├── agents/     base.py, naive.py, avellaneda.py, rl.py
│   │   ├── sim/        flow.py (order flow), simulator.py (episode loop)
│   │   ├── eval/       metrics.py, backtest.py
│   │   ├── models.py   Pydantic schemas
│   │   └── main.py     FastAPI app
│   ├── scripts/        train_rl.py, benchmark.py
│   ├── tests/          test_book.py, test_metrics.py
│   └── data/           rl_qtable.pkl (trained policy)
├── frontend/index.html trading terminal (single file, no build step)
├── Dockerfile, docker-compose.yml, Makefile, requirements.txt
```

---

## Extensions

- **Swap in a DQN.** The `MarketMaker.observe(reward, next_state, done)` hook and the discrete state/action encoding already match what a neural agent needs; replace the Q-table with a small network.
- **Richer state.** Add order-book imbalance or realised volatility to the agent's state — both are strong predictors of short-horizon price moves.
- **Latency and queue position.** Model the maker's position within a price level's FIFO queue, and add a reaction delay — this is where real market-making edge lives.
- **Multiple makers.** Run several agents at once and let them compete for the same flow.

---

## Notes & honesty

- The simulator is a *stylised* market (zero-intelligence background flow + an informed component), not a replay of real exchange data. It's built to make the inventory-risk tradeoff visible and reproducible, not to claim a live trading edge.
- All strategies lose money in a strong enough trend — pure market making with no directional view should. The point is *relative* risk control: how much less you lose, and how tightly you hold inventory, when the market moves.
