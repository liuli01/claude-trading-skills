"""延伸度与除权校正测试。"""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # scripts/ashare
import signal_filters as sf


def test_extension_flags_vertical_run():
    closes = [100.0] * 230 + list(np.linspace(100, 220, 20))
    info = sf.extension_from_closes(closes)
    assert info["extended"] is True
    assert info["ret_20d_pct"] > 50
    assert info["dist_ma20_pct"] > 25


def test_extension_flags_ten_day_surge():
    # 横盘后最后 10 天垂直拉升：20 日涨幅不极端，但 10 日涨幅触发
    closes = [100.0] * 240 + list(np.linspace(100, 136, 10))
    info = sf.extension_from_closes(closes)
    assert info["ret_10d_pct"] > 35
    assert info["ret_20d_pct"] < 50
    assert info["extended"] is True


def test_extension_exposes_ma50_distance():
    closes = list(np.linspace(80, 100, 50)) + [100.0] * 200
    info = sf.extension_from_closes(closes)
    assert info["dist_ma50_pct"] is not None
    assert info["extended"] is False


def test_extension_allows_orderly_uptrend():
    info = sf.extension_from_closes(np.linspace(100, 130, 250))
    assert info["extended"] is False
    assert info["ret_20d_pct"] < 50


def test_extension_returns_false_when_bars_insufficient():
    info = sf.extension_from_closes([1.0, 2.0, 3.0])
    assert info["extended"] is False
    assert info["ret_20d_pct"] is None


def test_adjust_pivot_for_ex_rights():
    pivot, factor = sf.adjust_pivot(27.32, last_close=26.02, prev_close=25.60)
    assert pivot == pytest.approx(26.88, abs=0.01)
    assert factor == pytest.approx(0.9839, abs=0.001)


def test_adjust_pivot_ignores_rounding_noise():
    pivot, factor = sf.adjust_pivot(244.48, last_close=233.17, prev_close=233.00)
    assert pivot == 244.48
    assert factor == 1.0


def test_reference_close_skips_today_bar():
    # 收盘后缓存已包含今天：昨收应取倒数第二根，而不是今天的收盘
    assert (
        sf.reference_close(["2026-12-02", "2026-12-03"], [16.54, 16.05], today="2026-12-03")
        == 16.54
    )
    # 盘中缓存只到昨天：昨收就是最后一根
    assert (
        sf.reference_close(["2026-12-01", "2026-12-02"], [16.80, 16.54], today="2026-12-03")
        == 16.54
    )
