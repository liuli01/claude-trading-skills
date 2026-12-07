"""市场宽度数学测试（TDD red）。"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import breadth_math as bm


def _series(n=260, drift=0.0, start=10.0):
    return start * np.exp(np.linspace(0, drift, n))


def test_pct_above_ma():
    # 两只在 MA50 上方（上涨），一只在下方（下跌）
    members = {
        "A": _series(drift=0.3),
        "B": _series(drift=0.2),
        "C": _series(drift=-0.3),
    }
    pct = bm.pct_above_ma(members, 50)
    assert abs(pct - 66.7) < 0.1


def test_pct_above_ma_skips_short_series():
    members = {"A": _series(n=260, drift=0.3), "B": np.array([10.0, 11.0])}
    assert bm.pct_above_ma(members, 50) == 100.0


def test_advance_decline():
    changes = [0.02, -0.01, 0.03, 0.0, -0.02]
    ad = bm.advance_decline(changes)
    assert ad["advancers"] == 2
    assert ad["decliners"] == 2
    assert ad["unchanged"] == 1
    assert ad["ratio"] == 1.0


def test_new_high_low_counts():
    members = {
        "A": _series(drift=0.4),  # 新高
        "B": _series(drift=-0.4),  # 新低
        "C": _series(drift=0.0),  # 都不是
    }
    nh = bm.new_high_low(members, n=250)
    assert nh["new_highs"] == 1
    assert nh["new_lows"] == 1


def test_breadth_score_bands():
    strong = bm.breadth_score(
        pct20=90, pct50=85, pct200=80, ad_ratio=3.0, new_highs=100, new_lows=10
    )
    weak = bm.breadth_score(pct20=10, pct50=15, pct200=20, ad_ratio=0.3, new_highs=5, new_lows=120)
    assert strong["score"] >= 75 and strong["level"] == "STRONG"
    assert weak["score"] <= 30 and weak["level"] == "PANIC"


def test_classify_breadth_levels():
    assert bm.classify_level(80) == "STRONG"
    assert bm.classify_level(60) == "NEUTRAL"
    assert bm.classify_level(40) == "WEAK"
    assert bm.classify_level(20) == "PANIC"
