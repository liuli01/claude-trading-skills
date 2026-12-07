"""红利成长回调数学：Wilder RSI、分红 CAGR、评分。

筛选目标（移植自 dividend-growth-pullback-screener）：
连续多年分红且分红在成长（默认 2 年 CAGR ≥10%）、股息率 ≥1.5%、
股价处于回调区（RSI14 ≤45）。
"""

from __future__ import annotations

import numpy as np

MIN_YIELD_PCT = 1.5
MIN_GROWTH_PCT = 10.0
MAX_RSI = 45.0


def rsi(closes: np.ndarray, period: int = 14) -> float | None:
    """Wilder RSI。数据不足返回 None。"""
    c = np.asarray(closes, float)
    if len(c) < period + 1:
        return None
    deltas = np.diff(c)
    gains = np.clip(deltas, 0, None)
    losses = np.clip(-deltas, 0, None)
    avg_gain = float(gains[:period].mean())
    avg_loss = float(losses[:period].mean())
    for i in range(period, len(deltas)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
    if avg_loss == 0 and avg_gain == 0:
        return 50.0
    if avg_loss == 0:
        return 100.0
    if avg_gain == 0:
        return 0.0
    rs = avg_gain / avg_loss
    return round(100 - 100 / (1 + rs), 2)


def dividend_growth(yearly: dict[int, float], years: int = 2) -> float | None:
    """最近年度相对 years 年前年度的分红 CAGR（%）。数据不足返回 None。"""
    if not yearly:
        return None
    latest = max(yearly)
    base_year = latest - years
    if base_year not in yearly or yearly[base_year] <= 0 or yearly[latest] <= 0:
        return None
    ratio = yearly[latest] / yearly[base_year]
    return round((ratio ** (1 / years) - 1) * 100, 2)


def score(growth_pct: float | None, yield_pct: float | None, rsi_value: float | None) -> dict:
    s_growth = 0
    if growth_pct is not None:
        if growth_pct >= 25:
            s_growth = 40
        elif growth_pct >= 15:
            s_growth = 30
        elif growth_pct >= 10:
            s_growth = 20
    s_yield = 0
    if yield_pct is not None:
        if yield_pct >= 4:
            s_yield = 30
        elif yield_pct >= 3:
            s_yield = 22
        elif yield_pct >= 2:
            s_yield = 15
        elif yield_pct >= 1.5:
            s_yield = 8
    s_rsi = 0
    if rsi_value is not None:
        if rsi_value <= 30:
            s_rsi = 30
        elif rsi_value <= 40:
            s_rsi = 22
        elif rsi_value <= 45:
            s_rsi = 15
        elif rsi_value <= 55:
            s_rsi = 6
    total = s_growth + s_yield + s_rsi
    grade = "A" if total >= 75 else "B" if total >= 60 else "C" if total >= 45 else "D"
    return {
        "total": total,
        "grade": grade,
        "components": {"growth": s_growth, "yield": s_yield, "pullback": s_rsi},
    }


def passes(
    growth_pct: float | None,
    yield_pct: float | None,
    rsi_value: float | None,
    min_growth: float = MIN_GROWTH_PCT,
    min_yield: float = MIN_YIELD_PCT,
    max_rsi: float = MAX_RSI,
) -> bool:
    if growth_pct is None or yield_pct is None or rsi_value is None:
        return False
    return growth_pct >= min_growth and yield_pct >= min_yield and rsi_value <= max_rsi
