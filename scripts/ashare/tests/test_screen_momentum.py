"""scripts/ashare/tests/test_screen_momentum.py"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import screen_momentum as sm


def _snapshot_fixture() -> pd.DataFrame:
    rows = [
        # code, name, price, turnover_rate, float_mv_yi, volume_lots → 期望保留?
        ("600519", "贵州茅台", 165.0, 0.5, 18313.7, 12950, True),
        ("002194", "武汉凡谷", 9.38, 4.59, 48.27, 236328, True),
        ("600001", "ST测试", 5.0, 2.0, 50.0, 1000, False),  # ST
        ("600002", "停牌股", 10.0, 2.0, 50.0, 0, False),  # 停牌(量=0)
        ("600003", "低价股", 2.5, 2.0, 50.0, 1000, False),  # 价格<3
        ("600004", "小市值", 10.0, 2.0, 15.0, 1000, False),  # 流通市值<20亿
        ("600005", "冷门股", 10.0, 0.3, 50.0, 1000, False),  # 换手率<0.5
        ("600006", "高价股", 350.0, 2.0, 50.0, 1000, False),  # 价格>300
    ]
    return pd.DataFrame(
        rows,
        columns=["code", "name", "price", "turnover_rate", "float_mv_yi", "volume_lots", "keep"],
    )


def test_coarse_filter():
    df = _snapshot_fixture()
    result = sm.coarse_filter(df)
    kept = set(result["code"])
    expected = set(df[df["keep"]]["code"])
    assert kept == expected


def make_bars(closes, spread=0.01, vol=1000) -> pd.DataFrame:
    """合成 bars：high/low 围绕 close ±spread，用于离线测试。"""
    closes = np.asarray(closes, dtype=float)
    return pd.DataFrame(
        {
            "date": pd.date_range("2025-01-01", periods=len(closes), freq="B"),
            "open": closes,
            "close": closes,
            "high": closes * (1 + spread),
            "low": closes * (1 - spread),
            "volume_lots": np.full(len(closes), vol),
            "amount": closes * vol,
            "amplitude_pct": spread * 200,
            "change_pct": 0.0,
            "turnover_rate": 1.0,
        }
    )


def test_trend_template_pass_on_uptrend():
    # 250 根稳定上升 K 线：趋势模板应全部通过
    closes = np.linspace(100, 180, 250)
    result = sm.trend_template(make_bars(closes))
    assert result["pass"] is True


def test_trend_template_fail_on_downtrend():
    closes = np.linspace(180, 100, 250)
    result = sm.trend_template(make_bars(closes))
    assert result["pass"] is False
    assert result["above_ma50_ma150"] is False


def test_trend_template_fail_on_insufficient_bars():
    result = sm.trend_template(make_bars(np.linspace(100, 150, 120)))
    assert result["pass"] is False


def _base_bars() -> pd.DataFrame:
    """先 250 根上升趋势，尾部 20 根波动逐级收敛且缩量。"""
    up = np.linspace(100, 180, 250)
    closes = np.concatenate(
        [
            up,
            [
                180,
                185,
                178,
                183,
                180.5,
                182,
                181,
                181.8,
                181.2,
                181.6,
                181.3,
                181.5,
                181.4,
                181.5,
                181.4,
                181.5,
                181.4,
                181.5,
                181.4,
                181.5,
            ],
        ]
    )
    bars = make_bars(closes, vol=1000)
    # 尾部 5 根缩量
    bars.loc[bars.index[-5:], "volume_lots"] = 500
    # 尾部构造收缩的高低点：前 15 根 spread 大，后 5 根极小
    bars.loc[bars.index[-20:-5], "high"] = bars["close"][-20:-5] * 1.03
    bars.loc[bars.index[-20:-5], "low"] = bars["close"][-20:-5] * 0.97
    bars.loc[bars.index[-5:], "high"] = bars["close"][-5:] * 1.002
    bars.loc[bars.index[-5:], "low"] = bars["close"][-5:] * 0.998
    return bars


def test_vcp_contraction_detects_tightening():
    result = sm.vcp_contraction(_base_bars())
    assert result["range_5d"] < result["range_10d"] < result["range_20d"]
    assert result["contracting"] is True
    assert result["volume_drying"] is True


def test_vcp_contraction_rejects_expansion():
    bars = _base_bars()
    bars.loc[bars.index[-5:], "high"] = bars["close"][-5:] * 1.10  # 尾部放大波动
    bars.loc[bars.index[-5:], "low"] = bars["close"][-5:] * 0.90
    assert sm.vcp_contraction(bars)["contracting"] is False


def test_pivot_and_grade():
    bars = _base_bars()
    pivot = sm.pivot_info(bars)
    assert pivot["pivot"] == pytest.approx(bars["high"].tail(20).max())
    assert pivot["near_pivot"] is True
    g = sm.grade({"pass": True}, sm.vcp_contraction(bars), pivot)
    assert g == "A"


def test_grade_rules():
    assert sm.grade({"pass": False}, {}, {}) is None
    t = {"pass": True}
    two_true = {"contracting": True, "volume_drying": True}
    assert sm.grade(t, two_true, {"near_pivot": False}) == "B"
    assert (
        sm.grade(t, {"contracting": False, "volume_drying": False}, {"near_pivot": False}) is None
    )


def test_select_stage2_sorts_by_turnover_rate():
    df = pd.DataFrame(
        {
            "code": ["600001", "000001", "300001", "688001"],
            "name": ["a", "b", "c", "d"],
            "turnover_rate": [0.5, 9.0, 3.0, 1.0],
        }
    )
    selected, total = sm.select_stage2(df, 2)
    assert total == 4
    assert list(selected["code"]) == ["000001", "300001"]  # 换手率最高的两只


def test_prefilter_by_trend_includes_passer_regardless_of_turnover():
    """趋势合格的票必须入选，与流动性排名无关。

    回归测试（2026-12-09）：老百姓 603883 因成交额排 815 被流动性截断漏掉，
    根因是"先按换手率/成交额截断再跑趋势模板"的顺序错误。趋势模板前置后，
    低换手但趋势合格的票不再被漏。
    """
    up = make_bars(np.linspace(100, 180, 250))  # 上升趋势：模板通过
    down = make_bars(np.linspace(180, 100, 250))  # 下降趋势：模板不通过
    loader = {"600519": up, "600002": down}
    passed, uncached = sm.prefilter_by_trend(["600519", "600002"], bars_loader=loader.get)
    assert passed == ["600519"]
    assert uncached == []


def test_prefilter_by_trend_marks_uncached():
    """无缓存的票进入 uncached 列表，不进入通过列表。"""
    loader = {"600519": make_bars(np.linspace(100, 180, 250))}
    passed, uncached = sm.prefilter_by_trend(["600519", "600999"], bars_loader=loader.get)
    assert passed == ["600519"]
    assert uncached == ["600999"]


def test_write_report(tmp_path):
    candidates = [
        {
            "code": "600519",
            "name": "贵州茅台",
            "price": 1465.0,
            "change_pct": 0.35,
            "grade": "A",
            "pivot": 1480.0,
            "distance_to_pivot_pct": 1.01,
            "range_5d": 1.2,
            "range_10d": 3.4,
            "range_20d": 6.8,
            "trend": {"above_ma50_ma150": True},
            "contracting": True,
            "volume_drying": True,
        }
    ]
    md_path, json_path = sm.write_report(candidates, tmp_path, date_str="20261201")
    assert md_path.name == "ashare_momentum_20261201.md"
    import json

    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["count"] == 1 and data["candidates"][0]["grade"] == "A"
    text = md_path.read_text(encoding="utf-8")
    assert "贵州茅台" in text and "A" in text


def test_extension_info_flags_vertical_run():
    closes = np.concatenate([np.full(230, 120.0), np.linspace(120, 220, 20)])
    info = sm.extension_info(make_bars(closes))
    assert info["extended"] is True
    assert info["ret_20d_pct"] > 50
    assert info["dist_ma20_pct"] > 25


def test_extension_info_allows_orderly_uptrend():
    info = sm.extension_info(make_bars(np.linspace(100, 130, 250)))
    assert info["extended"] is False
    assert info["ret_20d_pct"] < 50


def test_grade_marks_extended_stocks():
    trend = {"pass": True}
    contraction = {"contracting": True, "volume_drying": True}
    pivot = {"near_pivot": True}
    assert sm.grade(trend, contraction, pivot, extended=True) == "EXT"
    assert sm.grade(trend, contraction, pivot, extended=False) == "A"


def test_adjust_pivot_for_ex_rights():
    pivot, factor = sm.adjust_pivot(27.32, last_close=26.02, prev_close=25.60)
    assert pivot == pytest.approx(26.88, abs=0.01)
    assert factor == pytest.approx(0.9839, abs=0.001)


def test_adjust_pivot_ignores_rounding_noise():
    pivot, factor = sm.adjust_pivot(244.48, last_close=233.17, prev_close=233.00)
    assert pivot == 244.48
    assert factor == 1.0


def test_write_report_includes_extension_columns(tmp_path):
    candidates = [
        {
            "code": "002164",
            "name": "宁波东力",
            "price": 243.48,
            "change_pct": -8.24,
            "grade": "EXT",
            "pivot": 26.88,
            "distance_to_pivot_pct": 14.1,
            "range_5d": 5.0,
            "range_20d": 12.0,
            "ret_20d_pct": 60.2,
            "dist_ma20_pct": 23.0,
            "extended": True,
        }
    ]
    md_path, _ = sm.write_report(candidates, tmp_path, date_str="20261203")

    text = md_path.read_text(encoding="utf-8")
    assert "距MA20%" in text
    assert "20日涨幅%" in text
    assert "延伸过度" in text
    assert "EXT" in text
