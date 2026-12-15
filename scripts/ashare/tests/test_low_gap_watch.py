"""low_gap_watch 测试（TDD）：低位低开修复观察哨（只记录，不推荐）。"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import low_gap_watch as lg


def _bars(n=140, trend=0.05, gap_last=-0.6, close_last=None):
    closes = [100.0 + i * trend for i in range(n - 1)]
    closes.append(closes[-1] if close_last is None else close_last)
    opens = list(closes)
    opens[-1] = closes[-2] * (1 + gap_last / 100)
    return pd.DataFrame(
        {
            "date": pd.date_range("2026-01-01", periods=n, freq="D"),
            "open": opens,
            "close": closes,
            "high": [max(o, c) * 1.01 for o, c in zip(opens, closes)],
            "low": [min(o, c) * 0.99 for o, c in zip(opens, closes)],
            "amount": [1000.0] * n,
        }
    )


def test_sample_when_low_position_and_gap_down():
    bars = _bars()  # 缓涨→距120低约 7%内? trend 0.05*120=6% <10 ✓
    st = lg.evaluate(bars, gap_th=-0.5, pos_max=10.0)
    assert st["state"] == "SAMPLE"
    assert st["repaired_pct"] is not None


def test_quiet_when_gap_shallow():
    bars = _bars(gap_last=-0.1)
    st = lg.evaluate(bars, gap_th=-0.5, pos_max=10.0)
    assert st["state"] == "QUIET"


def test_quiet_when_position_high():
    bars = _bars(trend=0.3)  # 120日涨36% → 距低>10%
    st = lg.evaluate(bars, gap_th=-0.5, pos_max=10.0)
    assert st["state"] == "QUIET"


def test_append_dedup(tmp_path):
    rows = [{"date": "2026-12-15", "index": "上证指数", "repaired_pct": 0.5}]
    lg.append_samples(tmp_path, rows)
    lg.append_samples(tmp_path, rows)  # 同日同指数不重复
    df = pd.read_csv(tmp_path / "low_gap_samples.csv")
    assert len(df) == 1


def test_cumulative_summary():
    df = pd.DataFrame(
        {"date": ["a", "b", "c"], "index": ["x"] * 3, "repaired_pct": [0.5, -0.3, 0.2]}
    )
    s = lg.summarize_samples(df)
    assert s["n"] == 3
    assert abs(s["win_rate"] - 2 / 3) < 1e-3
