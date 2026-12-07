"""CANSLIM-lite 纯评分函数测试（TDD red）。"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import canslim_score as cs


def test_score_c_bands():
    assert cs.score_c(30.0) == 20
    assert cs.score_c(25.0) == 20
    assert cs.score_c(20.0) == 12
    assert cs.score_c(8.0) == 5
    assert cs.score_c(-5.0) == 0
    assert cs.score_c(None) == 0


def test_score_a_bands():
    assert cs.score_a(40.0) == 20
    assert cs.score_a(18.0) == 12
    assert cs.score_a(2.0) == 5
    assert cs.score_a(-1.0) == 0
    assert cs.score_a(float("nan")) == 0


def test_score_n_bands():
    assert cs.score_n(3.0) == 15
    assert cs.score_n(5.0) == 15
    assert cs.score_n(12.0) == 10
    assert cs.score_n(20.0) == 5
    assert cs.score_n(35.0) == 0
    assert cs.score_n(None) == 0


def test_score_s_bands():
    assert cs.score_s(4.0) == 15
    assert cs.score_s(2.0) == 15
    assert cs.score_s(10.0) == 15
    assert cs.score_s(1.5) == 8
    assert cs.score_s(12.0) == 8
    assert cs.score_s(0.3) == 3
    assert cs.score_s(20.0) == 3


def test_score_l_bands():
    assert cs.score_l(85) == 15
    assert cs.score_l(80) == 15
    assert cs.score_l(65) == 10
    assert cs.score_l(45) == 5
    assert cs.score_l(20) == 0


def test_score_m_bands():
    assert cs.score_m("NORMAL") == 15
    assert cs.score_m("CAUTION") == 8
    assert cs.score_m("HIGH") == 0
    assert cs.score_m("SEVERE") == 0
    assert cs.score_m(None) == 15  # 无闸门信息不惩罚，但标注


def test_grade_and_downgrade_when_m_zero():
    assert cs.grade(75, m_score=15) == "A"
    assert cs.grade(60, m_score=8) == "B"
    assert cs.grade(45, m_score=15) == "C"
    assert cs.grade(30, m_score=15) == "D"
    # HIGH/SEVERE（M=0）强制降一档
    assert cs.grade(75, m_score=0) == "B"
    assert cs.grade(60, m_score=0) == "C"
    assert cs.grade(35, m_score=0) == "D"


def test_rs_percentile_vs_benchmark():
    # 基准涨幅 10%；个股涨幅 30/20/5/-5 → 超额 20/10/-5/-15，分位应为 100/66.7/33.3/0
    pool = {"a": 0.30, "b": 0.20, "c": 0.05, "d": -0.05}
    pct = cs.rs_percentiles(pool, benchmark_gain=0.10)
    assert pct["a"] == 100.0
    assert round(pct["b"], 1) == 66.7
    assert round(pct["c"], 1) == 33.3
    assert pct["d"] == 0.0


def test_period_gain_from_bars():
    closes = [100.0] * 5 + [120.0]  # 120 日窗口取最近 121 个收盘
    bars = pd.DataFrame({"date": range(len(closes)), "close": closes})
    gain = cs.period_gain(bars, lookback=120)
    assert abs(gain - 0.20) < 1e-9


def test_latest_report_date():
    # 计入披露滞后：年报 04-30、Q1 04-30、Q2 08-31、Q3 10-31 后视为可用
    assert cs.latest_report_date("2026-12-02") == "20260930"
    assert cs.latest_report_date("2026-04-15") == "20250930"  # 年报/一季报尚未截止
    assert cs.latest_report_date("2026-05-01") == "20260331"
    assert cs.latest_report_date("2026-08-31") == "20260630"


def test_parse_fundamentals():
    df = pd.DataFrame(
        {
            "股票代码": ["600001", "600002"],
            "股票简称": ["甲", "乙"],
            "每股收益": [1.2, -0.3],
            "净利润-同比增长": [35.0, -12.0],
            "营业总收入-同比增长": [20.0, 5.0],
            "净资产收益率": [12.5, -2.0],
            "销售毛利率": [40.0, 18.0],
            "所处行业": ["银行", "化学制品"],
        }
    )
    out = cs.parse_fundamentals(df)
    assert out["600001"]["profit_yoy"] == 35.0
    assert out["600001"]["industry"] == "银行"
    assert out["600002"]["eps"] == -0.3


def test_parse_fundamentals_empty():
    assert cs.parse_fundamentals(pd.DataFrame()) == {}
