"""财报后反应评分（移植自 earnings-trade-analyzer 的 5 因子思路）。

因子与权重：跳空 25%、财报前 20 日趋势 30%、量能放大 20%、
MA200 位置 15%、MA50 位置 10%。等级：A ≥85；B ≥70；C ≥55；D <55。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

WEIGHTS = {"gap": 0.25, "trend": 0.30, "volume": 0.20, "ma200": 0.15, "ma50": 0.10}


def score_gap(gap_pct: float | None) -> int:
    if gap_pct is None:
        return 0
    if gap_pct >= 7:
        return 100
    if gap_pct >= 5:
        return 85
    if gap_pct >= 3:
        return 70
    if gap_pct >= 1:
        return 50
    if gap_pct >= 0:
        return 35
    return 0


def score_trend(trend_pct: float | None) -> int:
    if trend_pct is None:
        return 30
    if trend_pct >= 15:
        return 100
    if trend_pct >= 10:
        return 85
    if trend_pct >= 5:
        return 70
    if trend_pct >= 0:
        return 50
    if trend_pct >= -5:
        return 30
    return 10


def score_volume(ratio: float | None) -> int:
    if ratio is None:
        return 30
    if ratio >= 3:
        return 100
    if ratio >= 2:
        return 85
    if ratio >= 1.5:
        return 70
    if ratio >= 1:
        return 50
    return 30


def composite(
    gap: float | None,
    trend: float | None,
    volume: float | None,
    above_ma200: bool,
    above_ma50: bool,
) -> dict:
    scores = {
        "gap": score_gap(gap),
        "trend": score_trend(trend),
        "volume": score_volume(volume),
        "ma200": 100 if above_ma200 else 30,
        "ma50": 100 if above_ma50 else 40,
    }
    score = round(sum(scores[k] * WEIGHTS[k] for k in WEIGHTS), 1)
    return {"factor_scores": scores, "score": score, "grade": grade(score)}


def grade(score: float) -> str:
    if score >= 85:
        return "A"
    if score >= 70:
        return "B"
    if score >= 55:
        return "C"
    return "D"


def event_metrics(bars: pd.DataFrame, idx: int, trend_days: int = 20) -> dict | None:
    """事件日指标：跳空、当日涨幅、量能比、财报前趋势。"""
    if idx is None or idx < 1 or idx >= len(bars):
        return None
    prev_close = float(bars["close"].iloc[idx - 1])
    if prev_close <= 0:
        return None
    open_ = float(bars["open"].iloc[idx])
    close = float(bars["close"].iloc[idx])
    vols = bars["volume_lots"].astype(float)
    base = float(vols.iloc[max(0, idx - trend_days) : idx].mean())
    vol = float(vols.iloc[idx])
    trend = None
    if idx - trend_days >= 0:
        start = float(bars["close"].iloc[idx - trend_days])
        if start > 0:
            trend = (prev_close / start - 1) * 100
    return {
        "gap_pct": round((open_ / prev_close - 1) * 100, 2),
        "day_gain_pct": round((close / prev_close - 1) * 100, 2),
        "volume_ratio": round(vol / base, 2) if base > 0 else None,
        "trend_pct": round(trend, 2) if trend is not None else None,
    }


def ma_position(closes: np.ndarray) -> tuple[bool, bool]:
    c = np.asarray(closes, float)
    above_200 = len(c) >= 200 and bool(c[-1] > float(np.mean(c[-200:])))
    above_50 = len(c) >= 50 and bool(c[-1] > float(np.mean(c[-50:])))
    return above_200, above_50
