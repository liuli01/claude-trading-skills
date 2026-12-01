"""A股动量突破筛选器：两阶段（快照粗筛 → 日线精筛）。"""

from __future__ import annotations

import pandas as pd


def coarse_filter(snapshot: pd.DataFrame, min_price: float = 3.0, max_price: float = 300.0,
                  min_float_mv_yi: float = 20.0, min_turnover_rate: float = 0.5) -> pd.DataFrame:
    """Stage 1 粗筛：排除 ST/停牌，保留价格/流通市值/换手率达标者。"""
    mask = (
        ~snapshot["name"].astype(str).str.contains("ST", na=False)
        & snapshot["price"].between(min_price, max_price)
        & (snapshot["float_mv_yi"] >= min_float_mv_yi)
        & (snapshot["turnover_rate"] >= min_turnover_rate)
        & (snapshot["volume_lots"].fillna(0) > 0)
    )
    return snapshot[mask].reset_index(drop=True)


MIN_BARS = 240


def trend_template(bars: pd.DataFrame) -> dict:
    """Minervini Stage 2 简化版趋势模板。bars 按 date 升序。"""
    fail = {"pass": False, "above_ma50_ma150": False, "ma200_rising": False,
            "near_52w_high": False, "above_52w_low_30": False}
    if len(bars) < MIN_BARS:
        return fail
    close = bars["close"]
    ma50 = close.rolling(50).mean().iloc[-1]
    ma150 = close.rolling(150).mean().iloc[-1]
    ma200 = close.rolling(200).mean()
    c = close.iloc[-1]
    year = close.tail(250)
    conds = {
        "above_ma50_ma150": bool(c > ma50 > ma150),
        "ma200_rising": bool(ma200.iloc[-1] > ma200.iloc[-21]),
        "near_52w_high": bool(c >= year.max() * 0.75),
        "above_52w_low_30": bool(c >= year.min() * 1.30),
    }
    conds["pass"] = all(conds.values())
    return conds
