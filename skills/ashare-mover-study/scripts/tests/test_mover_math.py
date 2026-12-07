"""涨停研究数学测试（TDD red）。"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mover_math as mm


def _bars(rows):
    """rows: [(open, high, low, close, volume)]"""
    n = len(rows)
    return pd.DataFrame(
        {
            "date": pd.date_range("2026-08-03", periods=n),
            "open": [r[0] for r in rows],
            "high": [r[1] for r in rows],
            "low": [r[2] for r in rows],
            "close": [r[3] for r in rows],
            "volume_lots": [r[4] for r in rows],
        }
    )


def test_board_limit_pct_by_code():
    assert mm.board_limit_pct("600001") == 0.10
    assert mm.board_limit_pct("300001") == 0.20
    assert mm.board_limit_pct("301001") == 0.20
    assert mm.board_limit_pct("688001") == 0.20
    assert mm.board_limit_pct("830001") == 0.30
    assert mm.board_limit_pct("430001") == 0.30


def test_is_limit_up_with_rounding():
    bars = _bars([(10.0, 10.2, 9.9, 10.0, 100000), (10.5, 11.0, 10.4, 11.0, 200000)])
    assert mm.is_limit_up(bars, 1, "600001") is True
    # 20cm 板 +10% 不算涨停
    assert mm.is_limit_up(bars, 1, "300001") is False


def test_limit_up_detection_days():
    closes = [10.0, 11.0, 11.2, 12.32]
    highs = [10.2, 11.0, 11.3, 12.32]
    opens = [10.0, 10.6, 11.1, 12.0]
    lows = [9.9, 10.5, 11.0, 12.0]
    bars = _bars([(opens[i], highs[i], lows[i], closes[i], 100000) for i in range(4)])
    days = mm.limit_up_days(bars, "600001")
    assert days == [1, 3]


def test_forward_outcomes():
    rows = [
        (10.0, 10.2, 9.9, 10.0, 100000),
        (10.5, 11.0, 10.4, 11.0, 200000),  # 涨停日 idx1
        (11.6, 11.8, 11.3, 11.4, 150000),  # 次日
        (11.4, 12.5, 11.3, 12.0, 120000),
        (12.0, 12.2, 11.6, 11.8, 110000),
        (11.8, 13.5, 11.7, 13.0, 130000),
    ]
    bars = _bars(rows)
    out = mm.forward_outcomes(bars, idx=1)
    assert abs(out["next_open_gap"] - 0.0545) < 0.002  # 11.6/11.0-1
    assert abs(out["next_day_gain"] - 0.0364) < 0.002  # 11.4/11.0-1
    assert abs(out["max_5d_gain"] - 0.2273) < 0.002  # 13.5/11.0-1
    assert abs(out["close_5d_gain"] - 0.1818) < 0.002  # 13.0/11.0-1


def test_forward_outcomes_at_end():
    rows = [(10.0, 10.2, 9.9, 10.0, 100000), (10.5, 11.0, 10.4, 11.0, 200000)]
    assert mm.forward_outcomes(_bars(rows), idx=1) is None


def test_aggregate_stats():
    events = [
        {
            "next_day_gain": 0.02,
            "next_open_gap": 0.01,
            "max_5d_gain": 0.06,
            "close_5d_gain": 0.03,
            "board": "10cm",
        },
        {
            "next_day_gain": -0.03,
            "next_open_gap": -0.01,
            "max_5d_gain": 0.02,
            "close_5d_gain": -0.02,
            "board": "10cm",
        },
        {
            "next_day_gain": 0.08,
            "next_open_gap": 0.04,
            "max_5d_gain": 0.15,
            "close_5d_gain": 0.09,
            "board": "20cm",
        },
    ]
    stats = mm.aggregate_stats(events, group_key="board")
    assert stats["10cm"]["count"] == 2
    assert abs(stats["10cm"]["next_day_win_rate"] - 0.5) < 1e-9
    assert stats["20cm"]["count"] == 1
    assert abs(stats["20cm"]["avg_max_5d_gain"] - 0.15) < 1e-9
