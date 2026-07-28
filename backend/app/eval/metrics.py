"""Performance metrics for a market-making episode.

A market maker is not judged on PnL alone — a strategy that makes money by
taking wild inventory risk is worse than one that makes slightly less with a
tight, well-controlled book. So we report risk-adjusted return (Sharpe),
drawdown, and inventory statistics alongside PnL. This is the honest, measured
comparison that lets us say *why* one agent beats another.
"""
from __future__ import annotations

import numpy as np


def compute_metrics(pnl_curve: list[float], inventory_curve: list[int],
                    fills: int, volume: int) -> dict:
    pnl = np.asarray(pnl_curve, dtype=float)
    inv = np.asarray(inventory_curve, dtype=float)
    steps = np.diff(pnl, prepend=0.0)                 # per-step PnL change

    sharpe = 0.0
    if steps.std() > 1e-9:
        sharpe = float(steps.mean() / steps.std() * np.sqrt(len(steps)))

    running_max = np.maximum.accumulate(pnl)
    drawdown = float((running_max - pnl).max()) if len(pnl) else 0.0

    return {
        "final_pnl": round(float(pnl[-1]) if len(pnl) else 0.0, 2),
        "sharpe": round(sharpe, 3),
        "max_drawdown": round(drawdown, 2),
        "mean_abs_inventory": round(float(np.abs(inv).mean()) if len(inv) else 0.0, 2),
        "max_abs_inventory": int(np.abs(inv).max()) if len(inv) else 0,
        "terminal_inventory": int(inv[-1]) if len(inv) else 0,
        "fills": fills,
        "volume": volume,
    }
