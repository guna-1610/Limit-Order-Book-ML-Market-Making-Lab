"""Console strategy comparison — the backtest without the browser.

    python scripts/benchmark.py --episodes 40 --sigma 0.7 --drift 0.15

Prints a table of averaged metrics per strategy for a given market regime.
Handy for CI, experiments, or a quick sanity check after retraining.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.eval.backtest import backtest

Q_PATH = Path(__file__).resolve().parent.parent / "data" / "rl_qtable.pkl"
COLS = [("final_pnl", "PnL"), ("sharpe", "Sharpe"), ("max_drawdown", "MaxDD"),
        ("mean_abs_inventory", "Mean|inv|"), ("max_abs_inventory", "Max|inv|"), ("fills", "Fills")]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", type=int, default=40)
    ap.add_argument("--horizon", type=int, default=800)
    ap.add_argument("--sigma", type=float, default=0.7)
    ap.add_argument("--drift", type=float, default=0.15)
    a = ap.parse_args()

    strategies = ["naive", "avellaneda_stoikov", "rl_qlearning"]
    print(f"\nRegime: sigma={a.sigma}, drift={a.drift}, {a.episodes} episodes each\n")
    rep = backtest(strategies, episodes=a.episodes, horizon=a.horizon,
                   sigma=a.sigma, drift=a.drift, q_path=Q_PATH)

    print(f"{'strategy':<20}" + "".join(f"{c[1]:>12}" for c in COLS))
    print("-" * (20 + 12 * len(COLS)))
    for name, m in rep.items():
        print(f"{name:<20}" + "".join(f"{m[c[0]]:>12}" for c in COLS))
    print()


if __name__ == "__main__":
    main()
