"""红利成长回调数学测试（TDD red）。"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pullback_math as pm


def test_rsi_all_up_is_100():
    closes = np.linspace(10, 20, 40)
    assert pm.rsi(closes, 14) == 100.0


def test_rsi_all_down_is_0():
    closes = np.linspace(20, 10, 40)
    assert pm.rsi(closes, 14) == 0.0


def test_rsi_alternating_near_50():
    closes = np.array([10.0 + (0.2 if i % 2 else 0.0) for i in range(60)])
    value = pm.rsi(closes, 14)
    assert 40 <= value <= 60


def test_rsi_short_series_none():
    assert pm.rsi(np.array([10.0, 10.1, 10.2]), 14) is None


def test_dividend_growth_cagr():
    yearly = {2022: 0.5, 2023: 0.55, 2024: 0.66, 2025: 0.79}
    growth = pm.dividend_growth(yearly, years=2)  # 2025 vs 2023 的 2 年 CAGR
    assert abs(growth - 19.86) < 0.3
    growth3 = pm.dividend_growth(yearly, years=3)  # 2025 vs 2022
    assert abs(growth3 - 16.46) < 0.3


def test_dividend_growth_insufficient_years():
    assert pm.dividend_growth({2025: 0.5}, years=2) is None


def test_score_and_grade():
    strong = pm.score(growth_pct=30, yield_pct=3.0, rsi_value=35)
    weak = pm.score(growth_pct=5, yield_pct=1.0, rsi_value=60)
    assert strong["grade"] in ("A", "B")
    assert strong["total"] > weak["total"]
    assert weak["grade"] in ("C", "D") or weak["total"] < 55
