"""scripts/ashare/tests/test_screen_momentum.py"""
import sys
from pathlib import Path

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
