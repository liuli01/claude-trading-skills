"""gapdown_fade_watch 测试（TDD）：低开放量→尾盘买→次日盘中高点卖 观察哨。"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gapdown_fade_watch as gw


def _bars(n=80, close_end=None, gap_last=0.0, vol_last=2000.0):
    # 陡峭上行（每日+1.2）保证「距30日低>20%」
    closes = [100.0 + i * 1.2 for i in range(n - 1)]
    closes += [closes[-1] if close_end is None else close_end]
    lows = [c * 0.99 for c in closes]
    opens = list(closes)
    opens[-1] = closes[-2] * (1 + gap_last / 100)
    vols = [1000.0] * (n - 1) + [vol_last]
    return pd.DataFrame(
        {
            "date": pd.date_range("2026-01-01", periods=n, freq="D"),
            "open": opens,
            "close": closes,
            "high": [max(o, c) * 1.01 for o, c in zip(opens, closes)],
            "low": lows,
            "amount": vols,
        }
    )


def test_triggered_when_all_conditions_met():
    # 连续缓涨使今收距30日低>20%；低开-0.6%；量比2.0
    bars = _bars(gap_last=-0.6, vol_last=2000.0)
    st = gw.evaluate(bars, gap_th=-0.5)
    assert st["state"] == "TRIGGERED"
    assert st["dist30"] > 20


def test_no_trigger_when_gap_shallow():
    bars = _bars(gap_last=-0.1, vol_last=2000.0)
    st = gw.evaluate(bars, gap_th=-0.5)
    assert st["state"] != "TRIGGERED"


def test_no_trigger_when_volume_low():
    bars = _bars(gap_last=-0.6, vol_last=900.0)
    st = gw.evaluate(bars, gap_th=-0.5)
    assert st["state"] == "QUIET"


def test_no_trigger_when_near_low():
    # 收盘几乎贴住30日低 → dist30 小
    closes = [100.0] * 59 + [95.0] * 20 + [94.0]
    n = len(closes)
    opens = list(closes)
    opens[-1] = closes[-2] * 0.994
    vols = [1000.0] * (n - 1) + [2000.0]
    bars = pd.DataFrame(
        {
            "date": pd.date_range("2026-01-01", periods=n, freq="D"),
            "open": opens,
            "close": closes,
            "high": [max(o, c) * 1.01 for o, c in zip(opens, closes)],
            "low": [min(o, c) * 0.99 for o, c in zip(opens, closes)],
            "amount": vols,
        }
    )
    st = gw.evaluate(bars, gap_th=-0.5)
    assert st["state"] != "TRIGGERED"


def test_render_contains_rule_and_levels():
    bars = _bars(gap_last=-0.6, vol_last=2000.0)
    st = gw.evaluate(bars, gap_th=-0.5)
    md = gw.render_markdown({"上证指数": st}, "close", "20261215")
    assert "低开" in md and "盘中" in md
    assert "限价" in md
