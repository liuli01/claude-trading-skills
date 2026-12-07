"""利好不涨（news reaction failure）：Shapiro 第 2 步的 A 股近似。

在没有持仓拥挤度（COT）数据的情况下，用「事件前涨幅」作为拥挤度代理：
股价已大涨 → 市场预期高；此时利好公布却跑输基准，即「利好不涨」。

评分：拥挤度 40 + 反应不足 40 + 阴线 20。A ≥70；B ≥55；C <55。
"""

from __future__ import annotations

import numpy as np


def pre_run_up(closes: np.ndarray, days: int = 60) -> float | None:
    c = np.asarray(closes, float)
    if len(c) <= days or c[-days - 1] <= 0:
        return None
    return round((c[-1] / c[-days - 1] - 1) * 100, 2)


def excess_return(stock_gain: float, bench_gain: float) -> float:
    return round(stock_gain - bench_gain, 2)


def is_failure(
    crowded: bool, excess: float, min_crowding_pct: float = 20.0, run_up_pct: float | None = None
) -> bool:
    if run_up_pct is not None:
        crowded = run_up_pct >= min_crowding_pct
    return bool(crowded and excess <= 0)


def score_failure(run_up_pct: float, excess: float, negative_candle: bool) -> dict:
    s_crowd = 40 if run_up_pct >= 30 else 25 if run_up_pct >= 20 else 0
    s_react = 40 if excess <= -3 else 25 if excess <= -1 else 15 if excess <= 0 else 0
    s_candle = 20 if negative_candle else 10
    total = s_crowd + s_react + s_candle
    grade = "A" if total >= 70 else "B" if total >= 55 else "C"
    return {
        "total": total,
        "grade": grade,
        "components": {"crowding": s_crowd, "underreaction": s_react, "candle": s_candle},
    }
