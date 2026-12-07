"""PEAD 事件数学：事件定位、反应统计、阶段状态机与评分。

事件日 = 公告日后的首个交易日（公告多发生在盘后，反应在次日）。
阶段：MONITORING（事件后 1–2 日）→ PULLBACK → BREAKOUT，或 EXPIRED
（跌破反应日最低价 / 事件后超过 20 个交易日）。
"""

from __future__ import annotations

import pandas as pd

MAX_DAYS = 20
MONITORING_DAYS = 2


def event_index(bars: pd.DataFrame, announce_date: str) -> int | None:
    """公告日之后的首个交易日索引；公告晚于全部数据返回 None。"""
    if bars is None or bars.empty:
        return None
    dates = pd.to_datetime(bars["date"])
    announce = pd.Timestamp(announce_date)
    idx = int((dates > announce).to_numpy().argmax()) if (dates > announce).any() else None
    return idx


def reaction_stats(bars: pd.DataFrame, idx: int) -> dict | None:
    """反应日收益、跳空、量比（相对前 5 日均量）。"""
    if idx is None or idx < 1 or idx >= len(bars):
        return None
    prev_close = float(bars["close"].iloc[idx - 1])
    close = float(bars["close"].iloc[idx])
    open_ = float(bars["open"].iloc[idx])
    if prev_close <= 0:
        return None
    vols = bars["volume_lots"].astype(float)
    base = float(vols.iloc[max(0, idx - 6) : idx].mean())
    vol = float(vols.iloc[idx])
    return {
        "day_gain": round(close / prev_close - 1, 4),
        "gap": round(open_ / prev_close - 1, 4),
        "volume_ratio": round(vol / base, 2) if base > 0 else None,
    }


def classify_stage(bars: pd.DataFrame, idx: int, as_of_idx: int) -> str:
    """按事件后天数与相对反应日结构判定阶段。"""
    if idx is None or as_of_idx < idx:
        return "MONITORING"
    days = as_of_idx - idx
    if days > MAX_DAYS:
        return "EXPIRED"
    reaction_low = float(bars["low"].iloc[idx])
    reaction_high = float(bars["high"].iloc[idx])
    close = float(bars["close"].iloc[as_of_idx])
    if close < reaction_low:
        return "EXPIRED"
    if days <= MONITORING_DAYS:
        return "MONITORING"
    if close > reaction_high:
        return "BREAKOUT"
    return "PULLBACK"


def drift_gain(bars: pd.DataFrame, idx: int, as_of_idx: int) -> float | None:
    """事件日后至今的累计收益（从反应日收盘起算，与美股 PEAD 的 drift 对齐）。"""
    if idx is None or as_of_idx <= idx:
        return None
    base = float(bars["close"].iloc[idx])
    if base <= 0:
        return None
    return round(float(bars["close"].iloc[as_of_idx]) / base - 1, 4)


def _score_surprise(surprise_yoy: float | None) -> int:
    if surprise_yoy is None:
        return 0
    if surprise_yoy >= 50:
        return 30
    if surprise_yoy >= 30:
        return 20
    if surprise_yoy >= 20:
        return 10
    return 0


def _score_reaction(day_gain: float | None, volume_ratio: float | None) -> int:
    if day_gain is None:
        return 0
    if day_gain >= 0.05:
        base = 30
    elif day_gain >= 0.03:
        base = 20
    elif day_gain >= 0.01:
        base = 10
    else:
        base = 0
    if volume_ratio is not None and volume_ratio >= 2.0 and base > 0:
        base = min(base + 5, 30)
    return base


def _score_drift(drift: float | None) -> int:
    if drift is None:
        return 0
    if drift >= 0.10:
        return 25
    if drift >= 0.05:
        return 15
    if drift >= 0:
        return 8
    return 0


def _score_structure(above_reaction_close: bool) -> int:
    return 15 if above_reaction_close else 8


def grade(total: int) -> str:
    if total >= 70:
        return "A"
    if total >= 55:
        return "B"
    return "C"


def score_event(
    surprise_yoy: float | None,
    day_gain: float | None,
    volume_ratio: float | None,
    drift_gain: float | None,
    above_reaction_close: bool,
    stage: str,
) -> dict:
    scores = {
        "surprise": _score_surprise(surprise_yoy),
        "reaction": _score_reaction(day_gain, volume_ratio),
        "drift": _score_drift(drift_gain),
        "structure": _score_structure(above_reaction_close),
    }
    total = sum(scores.values())
    return {"scores": scores, "total": total, "grade": grade(total), "stage": stage}


def discover_events(bars: pd.DataFrame, announce_date: str) -> dict | None:
    """完整事件评估：定位、反应、漂移、阶段、评分。"""
    idx = event_index(bars, announce_date)
    stats = reaction_stats(bars, idx) if idx is not None else None
    if idx is None or stats is None:
        return None
    as_of = len(bars) - 1
    stage = classify_stage(bars, idx, as_of)
    drift = drift_gain(bars, idx, as_of)
    reaction_close = float(bars["close"].iloc[idx])
    above = float(bars["close"].iloc[as_of]) >= reaction_close
    return {
        "event_idx": idx,
        "event_date": str(pd.Timestamp(bars["date"].iloc[idx]).date()),
        "days_since": as_of - idx,
        "stage": stage,
        "reaction": stats,
        "drift_gain": drift,
        "above_reaction_close": bool(above),
        "reaction_high": float(bars["high"].iloc[idx]),
        "reaction_low": float(bars["low"].iloc[idx]),
    }
