"""Reinforcement-learning market maker — tabular Q-learning.

Rather than being told how to skew (like Avellaneda–Stoikov), this agent
*learns* a quoting policy from experience by trial and error against the
simulator.

  * State  — (inventory bucket, time bucket). Inventory is the dominant risk
             variable; time-to-close matters near the horizon.
  * Action — a (half-spread, centre-shift) pair from a discrete grid. The
             centre-shift is how the agent learns to lean against inventory.
  * Reward — change in mark-to-market PnL minus a small inventory penalty, so
             the agent is rewarded for capturing spread but punished for
             carrying risk (supplied by the simulator each step).

Tabular Q-learning is deliberate: it trains in seconds on CPU, the learned
policy is fully inspectable (you can print the Q-table), and it avoids the
reproducibility headaches of deep RL. The state/action interface is identical
to what a DQN would need, so swapping one in later is a drop-in change.
"""
from __future__ import annotations

import json
import pickle
from pathlib import Path

import numpy as np

from app.agents.base import MarketMaker, MarketState, Quote

MAX_INV = 10                      # inventory clamp for bucketing
N_INV = 2 * MAX_INV + 1           # inventory buckets
N_TIME = 4                        # time-remaining buckets
HALF_SPREADS = [1, 2, 3, 4, 5]    # action grid: quoted half-spread (ticks)
CENTRE_SHIFTS = [-3, -2, -1, 0, 1, 2, 3]  # action grid: centre lean (ticks)
ACTIONS = [(h, c) for h in HALF_SPREADS for c in CENTRE_SHIFTS]
N_ACTIONS = len(ACTIONS)
N_STATES = N_INV * N_TIME


def _state_index(inventory: int, t: int, horizon: int) -> int:
    inv = int(np.clip(inventory, -MAX_INV, MAX_INV)) + MAX_INV
    tb = min(int(t / max(horizon, 1) * N_TIME), N_TIME - 1)
    return inv * N_TIME + tb


class RLMaker(MarketMaker):
    name = "rl_qlearning"

    def __init__(self, size: int = 1, epsilon: float = 0.0,
                 alpha: float = 0.1, gamma: float = 0.95,
                 q: np.ndarray | None = None, rng: np.random.Generator | None = None) -> None:
        self.size = size
        self.epsilon = epsilon      # exploration (0 => greedy, for inference)
        self.alpha = alpha          # learning rate
        self.gamma = gamma          # discount
        self.Q = q if q is not None else np.zeros((N_STATES, N_ACTIONS))
        self.rng = rng or np.random.default_rng(0)
        self.training = False
        self._last_s: int | None = None
        self._last_a: int | None = None

    def reset(self) -> None:
        self._last_s = None
        self._last_a = None

    def _select(self, s_idx: int) -> int:
        if self.training and self.rng.random() < self.epsilon:
            return int(self.rng.integers(N_ACTIONS))
        return int(np.argmax(self.Q[s_idx]))

    def quote(self, s: MarketState) -> Quote:
        s_idx = _state_index(s.inventory, s.t, s.horizon)
        a_idx = self._select(s_idx)
        self._last_s, self._last_a = s_idx, a_idx
        half, shift = ACTIONS[a_idx]
        centre = s.mid + shift
        return Quote(
            bid_price=round(centre - half), bid_size=self.size,
            ask_price=round(centre + half), ask_size=self.size,
        )

    def observe(self, reward: float, next_state: MarketState, done: bool) -> None:
        if not self.training or self._last_s is None:
            return
        s, a = self._last_s, self._last_a
        ns = _state_index(next_state.inventory, next_state.t, next_state.horizon)
        target = reward + (0.0 if done else self.gamma * float(np.max(self.Q[ns])))
        self.Q[s, a] += self.alpha * (target - self.Q[s, a])

    # ---- persistence ----
    def save(self, path: Path) -> None:
        with open(path, "wb") as fh:
            pickle.dump(self.Q, fh)

    @classmethod
    def load(cls, path: Path, **kw) -> "RLMaker":
        with open(path, "rb") as fh:
            q = pickle.load(fh)
        return cls(q=q, **kw)
