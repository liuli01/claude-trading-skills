"""期货拥挤度数学测试（TDD red）。"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import crowding_math as cm


def test_percentile():
    values = np.arange(1, 101)
    assert cm.percentile(values, 100) == 100.0
    assert cm.percentile(values, 50) == 50.0
    assert cm.percentile(np.array([5.0]), 5.0) == 100.0


def test_basis_pct():
    assert abs(cm.basis_pct(3030.0, 3000.0) - 1.0) < 1e-9
    assert abs(cm.basis_pct(2970.0, 3000.0) + 0.99) < 0.02


def test_signal_bands():
    assert cm.signal(85, 0.5, 50) == "CROWDED_LONG"
    assert cm.signal(85, -0.8, 50) == "CROWDED_SHORT"
    assert cm.signal(70, -1.2, 95) == "EXTREME_FEAR"
    assert cm.signal(50, 0.0, 50) == "NEUTRAL"


def test_crowding_score():
    high = cm.crowding_score(90, 90, 2.0)
    low = cm.crowding_score(20, 20, 0.1)
    assert high > low
    assert high <= 100
    assert low >= 0
