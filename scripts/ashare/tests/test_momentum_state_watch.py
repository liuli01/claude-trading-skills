"""momentum_state_watch 测试（TDD）。"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import momentum_state_watch as mw


def _bars(n=300, rising=True, last_vol=5000.0):
    closes = [100.0 + i * 0.5 if rising else 300.0 - i * 0.5 for i in range(n)]
    vols = [1000.0] * (n - 1) + [last_vol]
    return pd.DataFrame(
        {
            "date": pd.date_range("2025-01-01", periods=n, freq="D"),
            "open": closes,
            "close": closes,
            "high": [c * 1.01 for c in closes],
            "low": [c * 0.99 for c in closes],
            "amount": vols,
        }
    )


def test_triggered_when_high_position_and_extreme_volume():
    st = mw.evaluate(_bars(rising=True, last_vol=5000.0))
    assert st["state"] == "TRIGGERED"
    assert st["price_pos"] >= 60
    assert st["vol_pct"] >= 80


def test_quiet_when_low_position():
    st = mw.evaluate(_bars(rising=False, last_vol=5000.0))
    assert st["state"] == "QUIET"


def test_quiet_on_insufficient_data():
    st = mw.evaluate(_bars(n=100))
    assert st["state"] == "QUIET"
    assert "note" in st
