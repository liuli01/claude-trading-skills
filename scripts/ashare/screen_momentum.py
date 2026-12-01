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
