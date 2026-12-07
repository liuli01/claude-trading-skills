"""财报后反应评分测试（TDD red）。"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import earnings_reaction as er


def test_gap_score_bands():
    assert er.score_gap(8.0) == 100
    assert er.score_gap(5.0) == 85
    assert er.score_gap(3.0) == 70
    assert er.score_gap(1.0) == 50
    assert er.score_gap(-1.0) == 0
    assert er.score_gap(None) == 0


def test_trend_score_bands():
    assert er.score_trend(16.0) == 100
    assert er.score_trend(10.0) == 85
    assert er.score_trend(6.0) == 70
    assert er.score_trend(2.0) == 50
    assert er.score_trend(-3.0) == 30
    assert er.score_trend(-10.0) == 10


def test_volume_score_bands():
    assert er.score_volume(3.5) == 100
    assert er.score_volume(2.0) == 85
    assert er.score_volume(1.6) == 70
    assert er.score_volume(1.1) == 50
    assert er.score_volume(0.8) == 30


def test_composite_and_grade():
    strong = er.composite(gap=8.0, trend=16.0, volume=3.5, above_ma200=True, above_ma50=True)
    weak = er.composite(gap=0.5, trend=-3.0, volume=0.8, above_ma200=False, above_ma50=False)
    assert strong["score"] >= 85 and strong["grade"] == "A"
    assert weak["score"] < 55 and weak["grade"] == "D"
    # 权重核对：0.25*100 + 0.30*100 + 0.20*100 + 0.15*100 + 0.10*100 = 100
    assert strong["score"] == 100.0


def test_event_metrics_from_bars():
    # 事件日索引 25：前一日收盘 10，事件日跳空高开 10.6，量能放大 3 倍
    closes = [10.0] * 25 + [11.2]
    opens = [10.0] * 25 + [10.6]
    vols = [100000] * 25 + [300000]
    bars = pd.DataFrame(
        {
            "date": pd.date_range("2026-10-01", periods=26),
            "open": opens,
            "high": [max(c, o) * 1.01 for c, o in zip(closes, opens)],
            "low": [min(c, o) * 0.99 for c, o in zip(closes, opens)],
            "close": closes,
            "volume_lots": vols,
        }
    )
    m = er.event_metrics(bars, idx=25, trend_days=20)
    assert abs(m["gap_pct"] - 6.0) < 1e-9
    assert abs(m["day_gain_pct"] - 12.0) < 1e-9
    assert abs(m["volume_ratio"] - 3.0) < 1e-9
    assert abs(m["trend_pct"] - 0.0) < 1e-9
