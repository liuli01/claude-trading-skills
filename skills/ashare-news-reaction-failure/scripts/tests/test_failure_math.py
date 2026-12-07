"""利好不涨（news reaction failure）测试（TDD red）。"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import failure_math as fm


def test_pre_run_up():
    closes = np.concatenate([np.full(40, 10.0), np.full(21, 12.0)])
    assert abs(fm.pre_run_up(closes, days=60) - 20.0) < 1e-9


def test_excess_return():
    assert fm.excess_return(stock_gain=2.0, bench_gain=1.0) == 1.0
    assert fm.excess_return(stock_gain=-1.0, bench_gain=1.0) == -2.0


def test_is_failure():
    assert fm.is_failure(crowded=True, excess=-1.5) is True
    assert fm.is_failure(crowded=True, excess=1.0) is False
    assert fm.is_failure(crowded=False, excess=-2.0) is False


def test_score_failure():
    strong = fm.score_failure(run_up_pct=35, excess=-3.5, negative_candle=True)
    weak = fm.score_failure(run_up_pct=21, excess=-0.2, negative_candle=False)
    assert strong["total"] >= 70
    assert strong["grade"] == "A"
    assert weak["total"] < 55
    assert weak["grade"] == "C"
