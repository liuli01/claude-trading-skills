"""数据加载测试：指数日线归一化（纯函数，不触网）。"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data_loader as dl


def test_normalize_tx_columns():
    """腾讯源：date/open/close/high/low/amount → volume=amount。"""
    raw = pd.DataFrame(
        {
            "date": ["2026-11-30", "2026-12-01"],
            "open": [3600.0, 3644.0],
            "close": [3674.0, 3653.0],
            "high": [3674.0, 3667.0],
            "low": [3592.0, 3640.0],
            "amount": [643970960.0, 546740435.0],
        }
    )
    df = dl.normalize_index_bars(raw, source="tx")
    assert list(df.columns) == ["date", "open", "close", "high", "low", "volume"]
    assert df["volume"].iloc[0] == 643970960.0
    assert df["date"].iloc[1] == "2026-12-01"


def test_normalize_em_columns():
    """东财源：volume 列直接可用，amount 丢弃。"""
    raw = pd.DataFrame(
        {
            "date": ["2026-11-30", "2026-12-01"],
            "open": [3600.0, 3644.0],
            "close": [3674.0, 3653.0],
            "high": [3674.0, 3667.0],
            "low": [3592.0, 3640.0],
            "volume": [6.4e8, 5.5e8],
            "amount": [7e11, 6e11],
            "amplitude": [2.0, 1.0],
            "pct_chg": [2.0, -0.5],
            "change": [73.0, -21.0],
            "turnover": [1.0, 0.9],
        }
    )
    df = dl.normalize_index_bars(raw, source="em")
    assert list(df.columns) == ["date", "open", "close", "high", "low", "volume"]
    assert df["volume"].iloc[0] == 6.4e8


def test_normalize_sorts_and_dedups():
    raw = pd.DataFrame(
        {
            "date": ["2026-12-01", "2026-11-30", "2026-12-01"],
            "open": [1, 1, 2],
            "close": [3653.0, 3674.0, 3653.0],
            "high": [1, 1, 2],
            "low": [1, 1, 2],
            "amount": [5.0, 6.0, 5.0],
        }
    )
    df = dl.normalize_index_bars(raw, source="tx")
    assert len(df) == 2
    assert df["date"].tolist() == ["2026-11-30", "2026-12-01"]
