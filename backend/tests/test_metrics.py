"""Tests for the performance metrics."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.eval.metrics import compute_metrics


def test_flat_pnl_zero_sharpe():
    m = compute_metrics([0, 0, 0, 0], [0, 0, 0, 0], fills=0, volume=0)
    assert m["final_pnl"] == 0.0
    assert m["sharpe"] == 0.0
    assert m["max_drawdown"] == 0.0


def test_monotonic_gain_no_drawdown():
    m = compute_metrics([1, 3, 4, 7, 9], [0, 1, 0, 1, 0], fills=4, volume=4)
    assert m["final_pnl"] == 9.0
    assert m["max_drawdown"] == 0.0          # never dips below a prior peak
    assert m["sharpe"] > 0                    # positive, varied per-step gains


def test_drawdown_measured_from_peak():
    m = compute_metrics([0, 10, 4, 6], [0, 0, 0, 0], fills=0, volume=0)
    assert m["max_drawdown"] == 6.0          # 10 -> 4 is the worst dip


def test_inventory_stats():
    m = compute_metrics([0, 0, 0], [-3, 5, -2], fills=0, volume=0)
    assert m["max_abs_inventory"] == 5
    assert m["terminal_inventory"] == -2
    assert m["mean_abs_inventory"] == round(10 / 3, 2)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ✓ {fn.__name__}")
    print(f"\n{len(fns)}/{len(fns)} metrics tests passed")
