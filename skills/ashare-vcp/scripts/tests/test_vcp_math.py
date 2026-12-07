"""VCP 数学测试（TDD red）。"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import vcp_math as vm


def _uptrend(n=260, start=10.0, drift=0.0015):
    return start * np.exp(np.linspace(0, drift * n, n))


def test_moving_average():
    assert vm.moving_average(np.array([1.0, 2.0, 3.0, 4.0]), 2)[-1] == 3.5


def test_trend_template_passes_uptrend():
    closes = _uptrend()
    result = vm.trend_template(closes, rs_percentile=85)
    assert result["ok"] is True
    assert result["fail_reasons"] == []


def test_trend_template_fails_downtrend():
    closes = _uptrend(drift=-0.0015)
    result = vm.trend_template(closes, rs_percentile=30)
    assert result["ok"] is False
    assert any("MA" in r or "52" in r or "RS" in r for r in result["fail_reasons"])


def test_find_swings_alternates():
    # 构造明确的高-低交替序列
    closes = []
    for peak, trough in [(100, 92), (99, 94), (98, 95.5)]:
        closes += list(np.linspace(90, peak, 8)) + list(np.linspace(peak, trough, 8))
    closes += [96.0] * 10
    swings = vm.find_swings(np.array(closes), window=4)
    highs = [s for s in swings if s["kind"] == "high"]
    lows = [s for s in swings if s["kind"] == "low"]
    assert len(highs) >= 3 and len(lows) >= 3


def test_find_contractions_decreasing():
    closes = []
    for peak, trough in [(100, 92), (99, 94), (98, 96)]:
        closes += list(np.linspace(90, peak, 8)) + list(np.linspace(peak, trough, 8))
    closes += [96.0] * 10
    swings = vm.find_swings(np.array(closes), window=4)
    contractions = vm.find_contractions(swings)
    depths = [c["depth_pct"] for c in contractions]
    assert len(contractions) >= 2
    assert depths == sorted(depths, reverse=True)  # 逐次收窄


def test_volume_dryup():
    bars = pd.DataFrame(
        {
            "high": [101, 99, 98],
            "low": [92, 94, 96],
            "close": [95, 95, 95],
            "volume_lots": [100000, 60000, 30000],
        }
    )
    contractions = [
        {"start_idx": 0, "end_idx": 0, "depth_pct": 8.0},
        {"start_idx": 1, "end_idx": 1, "depth_pct": 4.0},
        {"start_idx": 2, "end_idx": 2, "depth_pct": 2.0},
    ]
    assert vm.volume_dryup(bars, contractions) is True
    bars.loc[2, "volume_lots"] = 200000
    assert vm.volume_dryup(bars, contractions) is False


def test_recent_contractions_ignores_stale_swings():
    # 早期一次 50% 大回撤，最近 40 根是 6%→3% 的收窄：pivot 应取最近收缩的高点
    old = list(np.linspace(100, 50, 20)) + list(np.linspace(50, 100, 20))
    recent = (
        [100.0]
        + list(np.linspace(100, 94, 6))
        + list(np.linspace(94, 97, 5))
        + list(np.linspace(97, 94.1, 5))
        + list(np.linspace(94.1, 95, 6))
    )
    closes = np.array(old + recent)
    cons = vm.recent_contractions(closes, lookback=40)
    assert len(cons) == 2
    assert cons[0]["depth_pct"] > cons[1]["depth_pct"]
    assert vm.pivot_price(cons) == 97.0


def test_vcp_score_bands():
    strong = vm.score_vcp(
        trend_ok=True,
        contraction_count=3,
        shrinking=True,
        dryup=True,
        depth_final_pct=4.0,
        distance_to_pivot_pct=2.0,
    )
    weak = vm.score_vcp(
        trend_ok=False,
        contraction_count=1,
        shrinking=False,
        dryup=False,
        depth_final_pct=12.0,
        distance_to_pivot_pct=15.0,
    )
    assert strong["grade"] == "A"
    assert strong["total"] >= 70
    assert weak["grade"] == "C"
    assert weak["total"] < 55
