"""Kanchi 复盘监控触发测试（TDD red）。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import review_math as rm


def test_t1_dividend_cut():
    assert rm.t1_dividend_cut({2024: 0.6, 2025: 0.4}) is True
    assert rm.t1_dividend_cut({2024: 0.6, 2025: 0.55}) is False


def test_t2_yield_too_low():
    # 股息率跌破门槛的 2/3 → 估值过高，进入减仓评估
    assert rm.t2_yield_low(yield_pct=1.8, floor=3.0) is True
    assert rm.t2_yield_low(yield_pct=2.5, floor=3.0) is False


def test_t3_quality_deterioration():
    assert rm.t3_quality(roe=7.0, eps=1.0) is True
    assert rm.t3_quality(roe=12.0, eps=-0.1) is True
    assert rm.t3_quality(roe=12.0, eps=1.0) is False


def test_t4_price_breakdown():
    assert rm.t4_price_breakdown(price=11.0, buy_price=13.0) is True  # 跌破买点 10%
    assert rm.t4_price_breakdown(price=12.0, buy_price=13.0) is False


def test_t5_report_missing():
    assert rm.t5_report_missing(has_current_report=False) is True
    assert rm.t5_report_missing(has_current_report=True) is False


def test_severity_aggregation():
    triggers = {"t1": False, "t2": False, "t3": True, "t4": False, "t5": False}
    assert rm.severity(triggers) == "REVIEW"
    triggers["t1"] = True
    assert rm.severity(triggers) == "REVIEW"
    triggers = {"t1": False, "t2": True, "t3": False, "t4": False, "t5": False}
    assert rm.severity(triggers) == "WARN"
    triggers = {k: False for k in ("t1", "t2", "t3", "t4", "t5")}
    assert rm.severity(triggers) == "OK"
