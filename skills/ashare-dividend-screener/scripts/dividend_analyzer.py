"""A股分红明细解析与指标计算（移植自 value-dividend-screener 的核心思路）。

输入为 akshare `stock_history_dividend_detail(symbol, indicator="分红")` 的
DataFrame：公告日期, 送股, 转增, 派息, 进度, 除权除息日, 股权登记日, 红股上市日。
派息单位为「每10股派息（元，税前）」，每股分红 = 派息/10。
"""

from __future__ import annotations

import pandas as pd

MIN_YIELD_PCT = 2.0
MIN_STREAK = 3


def parse_yearly_dividends(df: pd.DataFrame) -> dict[int, float]:
    """按除权除息日所在日历年聚合每股分红（元）。只计「实施」且除权除息日非空的行。"""
    if df is None or df.empty:
        return {}
    work = df.copy()
    work = work[(work["进度"] == "实施") & (work["除权除息日"].notna())]
    if work.empty:
        return {}
    work["_year"] = pd.to_datetime(work["除权除息日"]).dt.year
    work["_dps"] = pd.to_numeric(work["派息"], errors="coerce").fillna(0.0) / 10.0
    grouped = work.groupby("_year")["_dps"].sum().round(4)
    return {int(y): float(v) for y, v in grouped.items() if v > 0}


def compute_metrics(yearly: dict[int, float], price: float, as_of_year: int) -> dict:
    """由年度分红序列计算 streak/dps_latest/growth/yield。

    streak 计数容忍「当年尚未到除息期」：若 as_of_year 无分红，则从 as_of_year-1
    开始往回数连续年份。
    """
    if not yearly:
        return {
            "dividend_years": 0,
            "streak": 0,
            "dps_latest": None,
            "growth_pct": None,
            "yield_pct": None,
            "latest_year": None,
        }
    years = sorted(yearly)
    latest_year = as_of_year if as_of_year in yearly else as_of_year - 1
    if latest_year not in yearly:
        latest_year = years[-1]
    # 从 latest_year 往回连续计数
    streak = 1
    y = latest_year - 1
    while y in yearly:
        streak += 1
        y -= 1
    dps_latest = yearly[latest_year]
    prior_year = latest_year - 1
    growth_pct = None
    if prior_year in yearly and yearly[prior_year] > 0:
        growth_pct = round((dps_latest / yearly[prior_year] - 1) * 100, 1)
    yield_pct = None
    if price and price > 0:
        yield_pct = round(dps_latest / price * 100, 2)
    return {
        "dividend_years": len(years),
        "streak": streak,
        "dps_latest": dps_latest,
        "growth_pct": growth_pct,
        "yield_pct": yield_pct,
        "latest_year": latest_year,
    }


def passes_filters(metrics: dict, min_yield: float, min_streak: int) -> bool:
    if metrics["streak"] < min_streak:
        return False
    y = metrics["yield_pct"]
    if y is None or y < min_yield:
        return False
    return True


def grade(metrics: dict) -> str:
    """A: yield≥4 且 streak≥5 且 growth>0；B: yield≥3 且 streak≥3；C: 其余。"""
    y = metrics["yield_pct"] or 0.0
    g = metrics["growth_pct"]
    if y >= 4.0 and metrics["streak"] >= 5 and g is not None and g > 0:
        return "A"
    if y >= 3.0 and metrics["streak"] >= 3:
        return "B"
    return "C"
