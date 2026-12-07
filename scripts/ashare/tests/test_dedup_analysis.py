"""去重自相关与评分单调性分析的单元测试。"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "ashare" / "backtest"))

import dedup_analysis as da  # noqa: E402


def make_events(rows: list[tuple]) -> pd.DataFrame:
    """rows: (code, source, idx, excess20)"""
    return pd.DataFrame(
        rows, columns=["code", "source", "idx", "excess20"]
    )


def test_dedup_keeps_first_of_cluster():
    df = make_events(
        [
            ("A", "vcp", 100, 1.0),
            ("A", "vcp", 101, 2.0),  # 与上一条间隔1日 → 同簇，丢弃
            ("A", "vcp", 105, 3.0),  # 距簇首5日 ≤10 → 同簇，丢弃
            ("A", "vcp", 120, 4.0),  # 距上一保留事件>10 → 新簇，保留
        ]
    )
    out = da.dedup_clusters(df, gap=10)
    assert out["idx"].tolist() == [100, 120]
    assert out["excess20"].tolist() == [1.0, 4.0]


def test_dedup_independent_per_code_source():
    df = make_events(
        [
            ("A", "vcp", 100, 1.0),
            ("B", "vcp", 101, 2.0),  # 不同股票，互不影响
            ("A", "momentum", 102, 3.0),  # 不同信号源，互不影响
        ]
    )
    out = da.dedup_clusters(df, gap=10)
    assert len(out) == 3


def test_dedup_gap_boundary():
    df = make_events(
        [
            ("A", "vcp", 100, 1.0),
            ("A", "vcp", 110, 2.0),  # 恰好间隔10 → 同簇（≤gap）
            ("A", "vcp", 121, 3.0),  # 间隔11 > 10 → 新簇
        ]
    )
    out = da.dedup_clusters(df, gap=10)
    assert out["idx"].tolist() == [100, 121]


def test_score_buckets_monotonic_check():
    df = pd.DataFrame(
        {
            "source": ["vcp"] * 40,
            "score": list(range(40)),
            "excess20": [float(i) for i in range(40)],  # 完全单调
        }
    )
    buckets = da.score_buckets(df, "vcp", n_buckets=4)
    assert len(buckets) == 4
    means = [b["mean_excess"] for b in buckets]
    assert means == sorted(means), "合成数据应严格单调"
    assert buckets[0]["score_min"] == 0
    assert buckets[-1]["score_max"] == 39
