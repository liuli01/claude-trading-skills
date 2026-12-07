"""分红解析与指标测试（TDD red）。"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dividend_analyzer as da


def _rows(specs):
    """specs: [(公告日期, 派息, 进度, 除权除息日)] → DataFrame（akshare 列结构）。"""
    return pd.DataFrame(
        {
            "公告日期": [s[0] for s in specs],
            "送股": [0] * len(specs),
            "转增": [0] * len(specs),
            "派息": [s[1] for s in specs],
            "进度": [s[2] for s in specs],
            "除权除息日": [s[3] for s in specs],
            "股权登记日": [s[3] for s in specs],
            "红股上市日": [None] * len(specs),
        }
    )


def test_parse_yearly_dividends_sums_by_ex_date_year():
    # 2024 年两次分红（中期+末期），2025 一次；含一条预案行应剔除
    df = _rows(
        [
            ("2024-04-01", 5.0, "实施", "2024-04-10"),
            ("2024-08-01", 4.0, "实施", "2024-08-10"),
            ("2025-04-01", 10.0, "实施", "2025-04-10"),
            ("2026-01-01", 20.0, "预案", None),
        ]
    )
    yearly = da.parse_yearly_dividends(df)
    assert yearly == {2024: 0.9, 2025: 1.0}  # 派息/10


def test_parse_empty_df():
    assert da.parse_yearly_dividends(pd.DataFrame()) == {}


def test_streak_continues_when_current_year_not_ex_dividend_yet():
    # 截至 2026 年中：2026 未到除息期；2025、2024、2023 连续 → streak 3
    df = _rows(
        [
            ("2023-05-01", 5.0, "实施", "2023-05-10"),
            ("2024-05-01", 5.0, "实施", "2024-05-10"),
            ("2025-05-01", 5.0, "实施", "2025-05-10"),
        ]
    )
    m = da.compute_metrics(da.parse_yearly_dividends(df), price=10.0, as_of_year=2026)
    assert m["streak"] == 3
    assert m["dividend_years"] == 3
    assert m["dps_latest"] == 0.5
    assert m["yield_pct"] == 5.0


def test_streak_breaks_on_gap_year():
    # 2023、2025 有分红，2024 缺 → streak 1（只算 2025）
    df = _rows(
        [
            ("2023-05-01", 5.0, "实施", "2023-05-10"),
            ("2025-05-01", 6.0, "实施", "2025-05-10"),
        ]
    )
    m = da.compute_metrics(da.parse_yearly_dividends(df), price=12.0, as_of_year=2026)
    assert m["streak"] == 1
    assert m["growth_pct"] is None  # 上一年（2024）无分红，无法算增长


def test_growth_computed_against_prior_dividend_year():
    df = _rows(
        [
            ("2024-05-01", 4.0, "实施", "2024-05-10"),
            ("2025-05-01", 5.0, "实施", "2025-05-10"),
        ]
    )
    m = da.compute_metrics(da.parse_yearly_dividends(df), price=10.0, as_of_year=2026)
    assert m["growth_pct"] == 25.0  # 0.5 vs 0.4


def test_grade_bands():
    a = {"streak": 6, "yield_pct": 4.5, "growth_pct": 5.0}
    b = {"streak": 3, "yield_pct": 3.2, "growth_pct": -3.0}
    c = {"streak": 3, "yield_pct": 2.1, "growth_pct": None}
    assert da.grade(a) == "A"
    assert da.grade(b) == "B"
    assert da.grade(c) == "C"


def test_passes_filters():
    assert da.passes_filters({"streak": 3, "yield_pct": 2.0}, min_yield=2.0, min_streak=3)
    assert not da.passes_filters({"streak": 2, "yield_pct": 5.0}, min_yield=2.0, min_streak=3)
    assert not da.passes_filters({"streak": 3, "yield_pct": 1.9}, min_yield=2.0, min_streak=3)
