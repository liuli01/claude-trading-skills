"""宏观 Regime 数学测试（TDD red）。"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import macro_math as mm


def test_trend_state():
    up = np.linspace(10, 20, 300)
    assert mm.trend_state(up) == 1
    down = np.linspace(20, 10, 300)
    assert mm.trend_state(down) == -1


def test_ratio_change_state():
    a = np.concatenate([np.full(20, 10.0), np.full(20, 12.0)])
    b = np.full(40, 10.0)
    assert mm.ratio_state(a, b) == 1  # 比值上涨 20%
    assert mm.ratio_state(b, a) == -1


def test_rate_state_bp():
    up = np.full(40, 2.0)
    up[-1] = 2.15  # 上行 15bp
    assert mm.rate_state(up) == -1
    down = np.full(40, 2.0)
    down[-1] = 1.85
    assert mm.rate_state(down) == 1
    flat = np.full(40, 2.0)
    assert mm.rate_state(flat) == 0


def test_volume_state():
    quiet = np.concatenate([np.full(120, 1e8), np.full(20, 7e7)])
    assert mm.volume_state(quiet) == -1
    active = np.concatenate([np.full(120, 1e8), np.full(20, 1.5e8)])
    assert mm.volume_state(active) == 1


def test_composite_regime():
    states = {"trend": 1, "size": 1, "growth": 1, "rate": 1, "curve": 0, "volume": 0}
    assert mm.composite_regime(states)["regime"] == "RISK_ON"
    states = {"trend": -1, "size": -1, "growth": -1, "rate": -1, "curve": 0, "volume": -1}
    out = mm.composite_regime(states)
    assert out["regime"] == "RISK_OFF"
    assert out["score"] == -5
    states = {"trend": 1, "size": -1, "growth": 0, "rate": 0, "curve": 0, "volume": 1}
    assert mm.composite_regime(states)["regime"] == "NEUTRAL"


def test_compute_states_accepts_string_dates():
    import pandas as pd

    import detect_macro_regime as dmr

    dates = [str(d.date()) for d in pd.date_range("2025-11-03", periods=260)]
    base = pd.DataFrame({"date": dates, "close": list(range(10, 270)),
                         "amount": [1e8] * 260})
    states = dmr.compute_states(base, base.copy(), base.copy(), None)
    assert states["trend"] in (-1, 1)
