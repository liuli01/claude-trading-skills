"""Episodic Pivot（事件驱动突破）测试（TDD red）。"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import episodic_pivot as ep


def test_prior_range_pct():
    # 事件前 20 根：最低 10，最高 12 → 区间 20%
    highs = [12.0] * 20
    lows = [10.0] * 20
    bars = pd.DataFrame(
        {
            "high": highs + [13.0],
            "low": lows + [11.0],
            "close": [11.0] * 20 + [12.8],
            "open": [11.0] * 20 + [11.5],
            "volume_lots": [100000] * 20 + [300000],
        }
    )
    assert abs(ep.prior_range_pct(bars, idx=20, days=20) - 20.0) < 1e-9


def test_event_metrics():
    closes = [10.0] * 20 + [11.0]
    opens = [10.0] * 20 + [10.5]
    vols = [100000] * 20 + [350000]
    bars = pd.DataFrame(
        {
            "high": [max(c, o) * 1.01 for c, o in zip(closes, opens)],
            "low": [min(c, o) * 0.99 for c, o in zip(closes, opens)],
            "close": closes,
            "open": opens,
            "volume_lots": vols,
        }
    )
    m = ep.event_metrics(bars, idx=20)
    assert abs(m["gap_pct"] - 5.0) < 1e-9
    assert abs(m["day_gain_pct"] - 10.0) < 1e-9
    assert abs(m["volume_ratio"] - 3.5) < 1e-9
    assert m["close_location_pct"] > 80


def test_is_episodic_pivot_bands():
    good = {"gap_pct": 4.0, "day_gain_pct": 6.0, "volume_ratio": 3.0}
    assert ep.is_episodic(good, prior_range=15.0) is True
    assert (
        ep.is_episodic({"gap_pct": 1.0, "day_gain_pct": 6.0, "volume_ratio": 3.0}, prior_range=15.0)
        is False
    )
    assert ep.is_episodic(good, prior_range=35.0) is False
    assert (
        ep.is_episodic({"gap_pct": 4.0, "day_gain_pct": 6.0, "volume_ratio": 1.0}, prior_range=15.0)
        is False
    )


def test_score_and_grade():
    strong = ep.score_ep(
        gap_pct=6, volume_ratio=4, day_gain_pct=8, prior_range_pct=10, close_location_pct=95
    )
    weak = ep.score_ep(
        gap_pct=3, volume_ratio=2.5, day_gain_pct=4, prior_range_pct=19, close_location_pct=55
    )
    assert strong["grade"] == "A"
    assert strong["total"] > weak["total"]
    assert weak["grade"] in ("B", "C")
