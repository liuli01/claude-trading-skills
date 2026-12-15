"""dip_next_open_watch 测试（TDD）：大跌次日低开买观察哨（上证/上证50 规则）。"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import dip_next_open_watch as dn


def _bars(n=40, last_day_pct=-3.5):
    # 末根=大跌日（close 模式即评估它；preview 模式视其为"昨日"）
    closes = [100.0] * (n - 1) + [100.0 * (1 + last_day_pct / 100)]
    opens = list(closes)
    return pd.DataFrame(
        {
            "date": pd.date_range("2026-01-01", periods=len(closes), freq="D"),
            "open": opens,
            "close": closes,
            "high": [c * 1.01 for c in closes],
            "low": [c * 0.99 for c in closes],
            "amount": [1000.0] * len(closes),
        }
    )


def test_close_mode_watch_tomorrow():
    # close 模式：当日跌≥3% → WATCH_TOMORROW
    bars = _bars()
    st = dn.evaluate_close(bars)
    assert st["state"] == "WATCH_TOMORROW"
    assert st["day_pct"] <= -3.0


def test_close_mode_quiet_when_small_drop():
    bars = _bars(last_day_pct=-1.0)
    st = dn.evaluate_close(bars)
    assert st["state"] == "QUIET"


def test_preview_triggered_when_dip_and_low_open():
    bars = _bars()
    st = dn.evaluate_preview(bars, today_gap=-0.6)
    assert st["state"] == "TRIGGERED"
    assert "开盘买" in st["advice"]


def test_preview_quiet_when_not_low_open():
    bars = _bars()
    st = dn.evaluate_preview(bars, today_gap=+0.3)
    assert st["state"] == "QUIET"


def test_render_contains_rule_and_etf():
    bars = _bars()
    st = dn.evaluate_preview(bars, today_gap=-0.6)
    md = dn.render_markdown({"上证指数": st}, "preview", "20261215")
    assert "大跌次日" in md and "510300" in md
