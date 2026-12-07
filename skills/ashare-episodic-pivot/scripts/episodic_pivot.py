"""Episodic Pivot：事件驱动突破（Stockbee 思路的 A 股近似）。

判定：跳空 ≥3%、当日涨幅 ≥4%、量能 ≥2.5 倍、事件前 20 日区间 ≤20%。
评分：跳空 30 + 量能 25 + 当日涨幅 20 + 底部紧致度 15 + 收盘强度 10。
等级：A ≥75；B ≥55；C <55。
"""

from __future__ import annotations

import pandas as pd

MIN_GAP_PCT = 3.0
MIN_GAIN_PCT = 4.0
MIN_VOLUME_RATIO = 2.5
MAX_PRIOR_RANGE_PCT = 20.0


def prior_range_pct(bars: pd.DataFrame, idx: int, days: int = 20) -> float | None:
    """事件前 days 根的最高-最低区间占最低价百分比。"""
    start = max(0, idx - days)
    window = bars.iloc[start:idx]
    if window.empty:
        return None
    hi = float(window["high"].max())
    lo = float(window["low"].min())
    if lo <= 0:
        return None
    return (hi - lo) / lo * 100


def event_metrics(bars: pd.DataFrame, idx: int, days: int = 20) -> dict | None:
    if idx is None or idx < 1 or idx >= len(bars):
        return None
    prev_close = float(bars["close"].iloc[idx - 1])
    if prev_close <= 0:
        return None
    open_ = float(bars["open"].iloc[idx])
    close = float(bars["close"].iloc[idx])
    high = float(bars["high"].iloc[idx])
    low = float(bars["low"].iloc[idx])
    vols = bars["volume_lots"].astype(float)
    base = float(vols.iloc[max(0, idx - days) : idx].mean())
    vol = float(vols.iloc[idx])
    rng = high - low
    return {
        "gap_pct": (open_ / prev_close - 1) * 100,
        "day_gain_pct": (close / prev_close - 1) * 100,
        "volume_ratio": vol / base if base > 0 else None,
        "close_location_pct": (close - low) / rng * 100 if rng > 0 else 100.0,
    }


def is_episodic(
    metrics: dict,
    prior_range: float | None,
    min_gap: float = MIN_GAP_PCT,
    min_gain: float = MIN_GAIN_PCT,
    min_volume: float = MIN_VOLUME_RATIO,
    max_range: float = MAX_PRIOR_RANGE_PCT,
) -> bool:
    if prior_range is None:
        return False
    return (
        metrics["gap_pct"] >= min_gap
        and metrics["day_gain_pct"] >= min_gain
        and (metrics["volume_ratio"] or 0) >= min_volume
        and prior_range <= max_range
    )


def score_ep(
    gap_pct: float,
    volume_ratio: float,
    day_gain_pct: float,
    prior_range_pct: float,
    close_location_pct: float,
) -> dict:
    s_gap = 30 if gap_pct >= 5 else 20 if gap_pct >= 3 else 8
    s_vol = 25 if volume_ratio >= 3 else 15 if volume_ratio >= 2.5 else 8
    s_gain = 20 if day_gain_pct >= 7 else 12 if day_gain_pct >= 4 else 5
    s_range = 15 if prior_range_pct <= 12 else 8 if prior_range_pct <= 20 else 3
    s_close = 10 if close_location_pct >= 80 else 5 if close_location_pct >= 60 else 2
    total = s_gap + s_vol + s_gain + s_range + s_close
    grade = "A" if total >= 75 else "B" if total >= 55 else "C"
    return {
        "total": total,
        "grade": grade,
        "components": {
            "gap": s_gap,
            "volume": s_vol,
            "gain": s_gain,
            "range": s_range,
            "close": s_close,
        },
    }
