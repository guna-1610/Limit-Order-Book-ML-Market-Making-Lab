"""Backtest harness — compare strategies over many random episodes.

A single episode is noise; a fair comparison averages metrics across many
independent random seeds, with every strategy seeing the *same* set of markets.
This is what turns 'the RL agent looks good' into 'across 50 markets the RL
agent matched Avellaneda-Stoikov's PnL at lower inventory risk'.
"""
from __future__ import annotations

from statistics import mean

import numpy as np

from app.agents.avellaneda import AvellanedaStoikov
from app.agents.naive import NaiveMaker
from app.agents.rl import RLMaker
from app.eval.metrics import compute_metrics
from app.sim.flow import FlowGenerator
from app.sim.simulator import Simulator


def build_agent(name: str, q_path=None) -> object:
    if name == "naive":
        return NaiveMaker()
    if name == "avellaneda_stoikov":
        return AvellanedaStoikov()
    if name == "rl_qlearning":
        if q_path and q_path.exists():
            return RLMaker.load(q_path, epsilon=0.0)
        return RLMaker(epsilon=0.0)
    raise ValueError(name)


def backtest(strategies: list[str], *, episodes: int = 50, horizon: int = 1000,
             sigma: float = 2.0, drift: float = 0.0, q_path=None,
             base_seed: int = 10_000) -> dict:
    report: dict[str, dict] = {}
    for name in strategies:
        rows = []
        for e in range(episodes):
            seed = base_seed + e                     # same markets for each strategy
            flow = FlowGenerator(sigma=sigma, drift=drift, seed=seed)
            sim = Simulator(horizon=horizon, flow=flow, frame_cap=1)
            agent = build_agent(name, q_path)
            res = sim.run(agent, record=False)
            rows.append(compute_metrics(res.pnl_curve, res.inventory_curve,
                                        res.fills, res.volume))
        report[name] = {
            "final_pnl": round(mean(r["final_pnl"] for r in rows), 2),
            "sharpe": round(mean(r["sharpe"] for r in rows), 3),
            "max_drawdown": round(mean(r["max_drawdown"] for r in rows), 2),
            "mean_abs_inventory": round(mean(r["mean_abs_inventory"] for r in rows), 2),
            "max_abs_inventory": round(mean(r["max_abs_inventory"] for r in rows), 1),
            "fills": round(mean(r["fills"] for r in rows), 1),
            "episodes": episodes,
        }
    return report
