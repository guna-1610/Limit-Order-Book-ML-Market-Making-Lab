"""Train the Q-learning market maker and save its policy.

Runs many simulated episodes with exploration decaying over time, so the agent
first explores quoting strategies and gradually exploits what works. The
learned Q-table is saved to data/ and loaded at inference (epsilon=0, greedy).

    python scripts/train_rl.py --episodes 400
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agents.rl import RLMaker
from app.sim.flow import FlowGenerator
from app.sim.simulator import Simulator

Q_PATH = Path(__file__).resolve().parent.parent / "data" / "rl_qtable.pkl"


def train(episodes: int = 400, horizon: int = 1000, sigma: float = 2.0) -> None:
    rng = np.random.default_rng(0)
    agent = RLMaker(epsilon=0.3, alpha=0.1, gamma=0.95, rng=rng)
    agent.training = True

    for ep in range(episodes):
        # decay exploration from 0.3 -> ~0.02
        agent.epsilon = max(0.02, 0.3 * (1 - ep / episodes))
        flow = FlowGenerator(sigma=sigma, drift=rng.uniform(-0.2, 0.2), seed=ep)
        sim = Simulator(horizon=horizon, flow=flow, frame_cap=1)
        res = sim.run(agent, record=False)
        if (ep + 1) % max(1, episodes // 10) == 0:
            print(f"  episode {ep+1:4d}/{episodes}  final_pnl={res.final_pnl:9.2f}  "
                  f"eps={agent.epsilon:.3f}  fills={res.fills}")

    Q_PATH.parent.mkdir(parents=True, exist_ok=True)
    agent.save(Q_PATH)
    visited = int((agent.Q != 0).any(axis=1).sum())
    print(f"\nSaved Q-table -> {Q_PATH}")
    print(f"States visited: {visited}/{agent.Q.shape[0]}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", type=int, default=400)
    ap.add_argument("--horizon", type=int, default=1000)
    ap.add_argument("--sigma", type=float, default=2.0)
    args = ap.parse_args()
    print(f"Training Q-learning maker: {args.episodes} episodes …")
    train(args.episodes, args.horizon, args.sigma)
