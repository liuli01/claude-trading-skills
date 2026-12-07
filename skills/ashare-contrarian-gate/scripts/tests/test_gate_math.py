"""逆向闸门测试（TDD red）。"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gate_math as gm


def _bars(closes):
    n = len(closes)
    return pd.DataFrame(
        {
            "date": pd.date_range("2026-09-01", periods=n),
            "open": closes,
            "high": [c * 1.01 for c in closes],
            "low": [c * 0.99 for c in closes],
            "close": closes,
            "volume_lots": [100000] * n,
        }
    )


def test_price_action_weak_after_event():
    # 事件后（idx 40）持续走弱：低于 MA20 且 MA20 下行
    closes = list(np.linspace(13, 13.5, 40)) + list(np.linspace(13.5, 11.5, 30))
    action = gm.assess_price_action(_bars(closes), event_idx=40)
    assert action["below_ma20"] is True
    assert action["ma20_declining"] is True
    assert action["new_high_after_event"] is False


def test_price_action_new_high_invalidates():
    closes = list(np.linspace(13, 13.5, 40)) + list(np.linspace(13.5, 15.0, 30))
    action = gm.assess_price_action(_bars(closes), event_idx=40)
    assert action["new_high_after_event"] is True


def test_gate_status_bands():
    assert (
        gm.gate_status(
            "A", {"below_ma20": True, "ma20_declining": True, "new_high_after_event": False}
        )
        == "READY"
    )
    assert (
        gm.gate_status(
            "A", {"below_ma20": False, "ma20_declining": False, "new_high_after_event": False}
        )
        == "WATCH"
    )
    assert (
        gm.gate_status(
            "A", {"below_ma20": True, "ma20_declining": True, "new_high_after_event": True}
        )
        == "REJECT"
    )
    assert (
        gm.gate_status(
            "C", {"below_ma20": True, "ma20_declining": True, "new_high_after_event": False}
        )
        == "REJECT"
    )
