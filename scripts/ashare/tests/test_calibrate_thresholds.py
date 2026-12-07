"""闸门阈值校准测试（TDD red）。"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import calibrate_thresholds as ct


def _bars(closes, vols=None, start="2025-01-01"):
    n = len(closes)
    return pd.DataFrame(
        {
            "date": pd.date_range(start, periods=n),
            "open": closes,
            "high": [c * 1.01 for c in closes],
            "low": [c * 0.99 for c in closes],
            "close": closes,
            "volume": vols if vols is not None else [1_000_000] * n,
        }
    )


def test_forward_return():
    closes = [10.0, 11.0, 12.0, 13.0]
    assert ct.forward_return(closes, 0, 2) == 20.0
    assert ct.forward_return(closes, 3, 5) is None


def test_risk_level_rises_with_distribution_days():
    # 连续下跌且量能递增 → 每天都是派发日 → d25 ≥ 6 → SEVERE
    closes = [100 * (1 - 0.01) ** i for i in range(80)]
    vols = [1_000_000 + i * 10_000 for i in range(80)]
    levels = ct.risk_level_series(_bars(closes, vols))
    assert levels[-1]["level"] == "SEVERE"
    assert levels[-1]["d25"] >= 6


def test_risk_level_normal_in_uptrend():
    closes = [100 * (1.01) ** i for i in range(60)]
    levels = ct.risk_level_series(_bars(closes))
    assert levels[-1]["level"] == "NORMAL"


def test_ftd_event_detection():
    # 30 天下跌（回撤 >3%），第 30 天见底，第 31 天起反弹；
    # 第 34 天（day 4）+1.5% 且放量 → 1.0% 阈值下命中 FTD
    closes = [100.0]
    for _ in range(29):
        closes.append(round(closes[-1] * 0.996, 3))
    closes.append(round(closes[-1] * 1.005, 3))  # day1
    closes.append(round(closes[-1] * 1.002, 3))
    closes.append(round(closes[-1] * 1.002, 3))
    closes.append(round(closes[-1] * 1.015, 3))  # day4 放量大涨
    for _ in range(10):
        closes.append(round(closes[-1] * 1.002, 3))
    vols = [1_000_000] * len(closes)
    vols[33] = 2_000_000  # day4 放量
    bars = _bars(closes, vols)
    events = ct.ftd_event_indices(bars, gain_pct=1.0)
    assert 33 in events
    assert ct.ftd_event_indices(bars, gain_pct=2.0) == []


def test_calibrate_ftd_thresholds_shapes():
    closes = [100.0]
    for _ in range(29):
        closes.append(round(closes[-1] * 0.996, 3))
    closes += [
        round(closes[-1] * 1.005, 3),
        round(closes[-1] * 1.002, 3),
        round(closes[-1] * 1.002, 3),
        round(closes[-1] * 1.015, 3),
    ]
    closes += [round(closes[-1] * 1.002, 3) for _ in range(25)]
    vols = [1_000_000] * len(closes)
    vols[33] = 2_000_000
    out = ct.calibrate_ftd_thresholds(_bars(closes, vols), thresholds=(1.0, 2.0), horizon=20)
    assert out["1.0"]["count"] == 1
    assert out["1.0"]["mean_fwd"] is not None
    assert out["2.0"]["count"] == 0


def test_dd_sensitivity_threshold_density():
    # 跌幅阈值越严格，SEVERE 天数占比越低（单调非增）
    closes = [1000.0]
    import math

    for i in range(1, 300):
        closes.append(round(closes[-1] * (1 + 0.004 * math.sin(i / 7.0) - 0.001), 2))
    vols = [1_000_000 + (i % 5) * 50_000 for i in range(len(closes))]
    out = ct.dd_sensitivity(_bars(closes, vols))
    shares = [out[k]["severe_share_pct"] for k in ("0.2", "0.3", "0.5", "0.8")]
    assert shares == sorted(shares, reverse=True)
