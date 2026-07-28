"""FastAPI service for the limit order book market-making lab.

Endpoints:
    GET  /api/health       liveness + whether the RL policy is trained
    GET  /api/strategies   the available makers and one-line descriptions
    POST /api/simulate     run one episode; returns replay frames + metrics
    POST /api/backtest     average metrics across many episodes per strategy
    GET  /                 serve the frontend

Simulations are computed server-side in full and returned as a frame series
the UI replays. This keeps the run deterministic and reproducible (same seed →
same market) and avoids fragile real-time streaming.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.agents.avellaneda import AvellanedaStoikov
from app.agents.naive import NaiveMaker
from app.agents.rl import RLMaker
from app.eval.backtest import backtest
from app.eval.metrics import compute_metrics
from app.models import (BacktestRequest, BacktestResponse, SimRequest,
                        SimResponse, StrategyInfo)
from app.sim.flow import FlowGenerator
from app.sim.simulator import Simulator

TICK_SIZE = 0.01
Q_PATH = Path(__file__).resolve().parent.parent / "data" / "rl_qtable.pkl"

app = FastAPI(title="Limit Order Book — Market Making Lab", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

STRATEGIES = [
    ("naive", "Naive fixed-spread", "Symmetric quotes at a constant spread; ignores inventory. The baseline."),
    ("avellaneda_stoikov", "Avellaneda\u2013Stoikov", "Skews quotes by inventory and widens with risk; the model-based benchmark."),
    ("rl_qlearning", "RL (Q-learning)", "Learned quoting policy trained to capture spread while penalising inventory."),
]


def _make(strategy: str):
    if strategy == "naive":
        return NaiveMaker()
    if strategy == "avellaneda_stoikov":
        return AvellanedaStoikov()
    if strategy == "rl_qlearning":
        return RLMaker.load(Q_PATH, epsilon=0.0) if Q_PATH.exists() else RLMaker(epsilon=0.0)
    raise HTTPException(400, f"unknown strategy: {strategy}")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "rl_trained": Q_PATH.exists()}


@app.get("/api/strategies", response_model=list[StrategyInfo])
def strategies() -> list[StrategyInfo]:
    return [StrategyInfo(id=i, name=n, blurb=b,
                         trained=(i != "rl_qlearning") or Q_PATH.exists())
            for i, n, b in STRATEGIES]


@app.post("/api/simulate", response_model=SimResponse)
def simulate(req: SimRequest) -> SimResponse:
    flow = FlowGenerator(sigma=req.sigma, drift=req.drift, seed=req.seed)
    sim = Simulator(horizon=req.horizon, flow=flow, frame_cap=280)
    res = sim.run(_make(req.strategy), record=True)
    metrics = compute_metrics(res.pnl_curve, res.inventory_curve, res.fills, res.volume)
    return SimResponse(
        strategy=res.strategy, tick_size=TICK_SIZE,
        frames=[f.__dict__ for f in res.frames],
        pnl_curve=[round(x, 2) for x in res.pnl_curve],
        inventory_curve=res.inventory_curve,
        metrics=metrics,
        params={"sigma": req.sigma, "drift": req.drift, "seed": req.seed, "horizon": req.horizon},
    )


@app.post("/api/backtest", response_model=BacktestResponse)
def run_backtest(req: BacktestRequest) -> BacktestResponse:
    report = backtest(req.strategies, episodes=req.episodes, horizon=req.horizon,
                      sigma=req.sigma, drift=req.drift, q_path=Q_PATH)
    return BacktestResponse(report=report, params=req.model_dump())


_FRONTEND = Path(__file__).resolve().parent.parent.parent / "frontend"
if (_FRONTEND / "index.html").exists():
    app.mount("/static", StaticFiles(directory=str(_FRONTEND)), name="static")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(str(_FRONTEND / "index.html"))
