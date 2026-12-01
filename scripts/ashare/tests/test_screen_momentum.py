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
        ("600001", "ST测试", 5.0, 2.0, 50.0, 1000, False),      # ST
        ("600002", "停牌股", 10.0, 2.0, 50.0, 0, False),        # 停牌(量=0)
        ("600003", "低价股", 2.5, 2.0, 50.0, 1000, False),      # 价格<3
        ("600004", "小市值", 10.0, 2.0, 15.0, 1000, False),     # 流通市值<20亿
        ("600005", "冷门股", 10.0, 0.3, 50.0, 1000, False),     # 换手率<0.5
        ("600006", "高价股", 350.0, 2.0, 50.0, 1000, False),    # 价格>300
    ]
    return pd.DataFrame(rows, columns=["code", "name", "price", "turnover_rate",
                                       "float_mv_yi", "volume_lots", "keep"])


def test_coarse_filter():
    df = _snapshot_fixture()
    result = sm.coarse_filter(df)
    kept = set(result["code"])
    expected = set(df[df["keep"]]["code"])
    assert kept == expected


def make_bars(closes, spread=0.01, vol=1000) -> pd.DataFrame:
    """合成 bars：high/low 围绕 close ±spread，用于离线测试。"""
    closes = np.asarray(closes, dtype=float)
    return pd.DataFrame({
        "date": pd.date_range("2025-01-01", periods=len(closes), freq="B"),
        "open": closes, "close": closes,
        "high": closes * (1 + spread), "low": closes * (1 - spread),
        "volume_lots": np.full(len(closes), vol), "amount": closes * vol,
        "amplitude_pct": spread * 200, "change_pct": 0.0, "turnover_rate": 1.0,
    })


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
