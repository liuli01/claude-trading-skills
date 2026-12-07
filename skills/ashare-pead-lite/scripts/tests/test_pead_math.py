"""PEAD 事件数学测试（TDD red）。"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pead_math as pm


def _bars(closes, opens=None, volumes=None, start="2026-09-01"):
    n = len(closes)
    return pd.DataFrame(
        {
            "date": pd.date_range(start, periods=n),
            "open": opens if opens is not None else closes,
            "high": [max(c, o) * 1.01 for c, o in zip(closes, opens or closes)],
            "low": [min(c, o) * 0.99 for c, o in zip(closes, opens or closes)],
            "close": closes,
            "volume_lots": volumes if volumes is not None else [100000] * n,
        }
    )


def test_event_index_first_bar_strictly_after_announcement():
    bars = _bars([10.0] * 5)  # 交易日 09-01 至 09-05
    assert pm.event_index(bars, "2026-09-03") == 3  # 09-04 为事件日
    assert pm.event_index(bars, "2026-09-04") == 4  # 严格取公告日之后
    assert pm.event_index(bars, "2026-08-20") == 0  # 公告早于窗口 → 首根


def test_reaction_stats():
    closes = [10.0, 10.0, 10.0, 11.0, 11.2]
    opens = [10.0, 10.0, 10.0, 10.6, 11.1]
    volumes = [100000, 100000, 100000, 300000, 100000]
    bars = _bars(closes, opens, volumes)
    r = pm.reaction_stats(bars, idx=3)
    assert abs(r["day_gain"] - 0.10) < 1e-9
    assert abs(r["gap"] - 0.06) < 1e-9
    assert abs(r["volume_ratio"] - 3.0) < 1e-9


def test_reaction_stats_first_bar_none():
    bars = _bars([10.0] * 5)
    assert pm.reaction_stats(bars, idx=0) is None


def test_stage_monitoring_then_pullback_then_breakout():
    # 事件日 11.0（低点约 10.89），回撤不破低点，第 8 日突破反应日高点
    closes = [10.0, 10.0, 11.0, 10.95, 10.93, 10.92, 10.95, 11.2, 11.3]
    high = [10.1, 10.1, 11.1, 11.0, 10.98, 10.95, 10.99, 11.15, 11.35]
    bars = _bars(closes)
    bars["high"] = high
    idx = 2
    assert pm.classify_stage(bars, idx, as_of_idx=4) == "MONITORING"
    assert pm.classify_stage(bars, idx, as_of_idx=5) == "PULLBACK"
    assert pm.classify_stage(bars, idx, as_of_idx=7) == "BREAKOUT"


def test_stage_expired_on_breakdown():
    closes = [10.0, 10.0, 11.0, 10.9, 10.4]
    bars = _bars(closes)
    bars.loc[2, "low"] = 10.5
    assert pm.classify_stage(bars, 2, as_of_idx=4) == "EXPIRED"


def test_stage_expired_after_window():
    closes = [10.0, 10.0, 11.0] + [11.0] * 25
    bars = _bars(closes)
    assert pm.classify_stage(bars, 2, as_of_idx=25) == "EXPIRED"


def test_score_event_components():
    result = pm.score_event(
        surprise_yoy=60.0,
        day_gain=0.06,
        volume_ratio=2.5,
        drift_gain=0.08,
        above_reaction_close=True,
        stage="PULLBACK",
    )
    assert result["scores"]["surprise"] == 30
    assert result["scores"]["reaction"] == 30  # 20 + 量比加分 5 → 25? 见实现
    assert result["scores"]["drift"] == 15
    assert result["scores"]["structure"] == 15
    assert result["grade"] in ("A", "B", "C")
