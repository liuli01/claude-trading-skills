"""主题强度计算测试（TDD red）。"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import theme_math as tm


def _series(n=120, drift=0.0, start=10.0):
    return start * np.exp(np.linspace(0, drift, n))


def test_stock_metrics_returns():
    # 后 21 根从 10 → 12 线性上涨：20 日收益 = +20%
    closes = np.concatenate([np.full(60, 10.0), np.linspace(10.0, 12.0, 21)])
    m = tm.stock_metrics(closes)
    assert abs(m["ret_20d"] - 0.20) < 1e-9
    assert m["ret_60d"] > 0
    assert m["above_ma50"] is True


def test_stock_metrics_short_series_none():
    assert tm.stock_metrics(np.array([10.0, 10.5])) is None


def test_theme_metrics_breadth_and_medians():
    members = {
        "A": {"ret_20d": 0.10, "ret_60d": 0.20, "above_ma50": True},
        "B": {"ret_20d": 0.05, "ret_60d": 0.10, "above_ma50": True},
        "C": {"ret_20d": -0.05, "ret_60d": 0.0, "above_ma50": False},
        "D": {"ret_20d": 0.12, "ret_60d": 0.30, "above_ma50": True},
    }
    stat = tm.theme_metrics("测试主题", members)
    assert stat["count"] == 4
    assert stat["breadth_pct"] == 75.0
    assert abs(stat["ret_20d_median"] - 0.075) < 1e-9
    assert abs(stat["ret_60d_median"] - 0.15) < 1e-9


def test_classify_bands():
    assert (
        tm.classify({"ret_20d_median": 0.08, "ret_60d_median": 0.20, "breadth_pct": 70})
        == "LEADING"
    )
    assert (
        tm.classify({"ret_20d_median": 0.03, "ret_60d_median": 0.10, "breadth_pct": 45})
        == "EMERGING"
    )
    assert (
        tm.classify({"ret_20d_median": -0.03, "ret_60d_median": 0.10, "breadth_pct": 55})
        == "FADING"
    )
    assert (
        tm.classify({"ret_20d_median": -0.05, "ret_60d_median": -0.10, "breadth_pct": 20}) == "WEAK"
    )


def test_rank_themes_scoring_monotonic():
    stats = [
        {"theme": "强", "ret_20d_median": 0.10, "ret_60d_median": 0.30, "breadth_pct": 80},
        {"theme": "中", "ret_20d_median": 0.00, "ret_60d_median": 0.05, "breadth_pct": 50},
        {"theme": "弱", "ret_20d_median": -0.08, "ret_60d_median": -0.15, "breadth_pct": 20},
    ]
    ranked = tm.rank_themes(stats)
    assert [r["theme"] for r in ranked] == ["强", "中", "弱"]
    assert ranked[0]["signal"] == "LEADING"
    assert ranked[-1]["signal"] == "WEAK"
    assert ranked[0]["score"] > ranked[1]["score"] > ranked[2]["score"]
