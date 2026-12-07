"""衰竭锤子信号（移植 stockbee-exhaustion-hammer-screener）。

前动量股回调 6%-35% 后，出现"下穿回收 + 长下影锤子"K线，
视为卖压衰竭的反转买点。量能确认区间 [0.5, 2.0] 为A股自定义（未校准）。
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
from stockbee_core import Bar, close_location_pct, lower_wick_pct, upper_wick_pct, wick_to_body


@dataclass(frozen=True)
class HammerParams:
    recent_high_lookback: int = 40  # 前动量高点回溯窗口（不含当日）
    min_pullback_pct: float = 6.0  # 自高点最小回撤 %
    max_pullback_pct: float = 35.0  # 自高点最大回撤 %
    undercut_lookback: int = 5  # 下穿参考窗口
    min_lower_wick_pct: float = 40.0  # 下影线 ≥ 40% 振幅
    max_upper_wick_pct: float = 35.0  # 上影线 ≤ 35% 振幅
    min_wick_to_body: float = 1.5  # 下影/实体 ≥ 1.5
    min_close_location: float = 50.0  # 收盘位于上半区
    vol_ratio_min: float = 0.5  # 量比下限（对20日均量）
    vol_ratio_max: float = 2.0  # 量比上限（高潮放量否决）


def evaluate_hammer(bars: pd.DataFrame, params: HammerParams = HammerParams()) -> dict | None:
    """评估最新一根日线是否构成衰竭锤子。返回信号 dict 或 None。"""
    if len(bars) < params.recent_high_lookback + 1:
        return None
    latest_row = bars.iloc[-1]
    amount = latest_row.get("amount")
    latest = Bar(
        date=str(latest_row["date"]),
        open=float(latest_row["open"]),
        close=float(latest_row["close"]),
        high=float(latest_row["high"]),
        low=float(latest_row["low"]),
        volume=float(latest_row["volume_lots"]),
        amount=float(amount) if pd.notna(amount) and amount is not None else None,
    )
    prior = bars.iloc[:-1]

    # 前动量：回溯窗口内最高价；当前回撤在 [6%, 35%]
    recent_high = float(prior["high"].tail(params.recent_high_lookback).max())
    pullback_pct = (recent_high - latest.close) / recent_high * 100 if recent_high > 0 else 0.0
    if not (params.min_pullback_pct <= pullback_pct <= params.max_pullback_pct):
        return None

    # 下穿回收：最低价跌破前 N 日最低点，收盘收回其上
    prior_low = float(prior["low"].tail(params.undercut_lookback).min())
    if not (latest.low < prior_low and latest.close > prior_low):
        return None

    # 锤子几何
    lw = lower_wick_pct(latest)
    uw = upper_wick_pct(latest)
    w2b = wick_to_body(latest)
    loc = close_location_pct(latest)
    if lw < params.min_lower_wick_pct or uw > params.max_upper_wick_pct:
        return None
    if w2b is None or w2b < params.min_wick_to_body:
        return None
    if loc < params.min_close_location:
        return None

    # 量能确认：对 20 日均量的比值在 [0.5, 2.0]，缩量（<1）加分
    avg_vol = float(prior["volume_lots"].tail(20).mean())
    vol_ratio = latest.volume / avg_vol if avg_vol > 0 else 0.0
    if not (params.vol_ratio_min <= vol_ratio <= params.vol_ratio_max):
        return None

    # 评分（自定义，未校准）：几何越好分越高
    score = 20 + min(w2b, 3.0) * 5 + (5 if vol_ratio < 1.0 else 0)
    score = int(round(score))
    grade = "A" if score >= 30 else "B" if score >= 25 else "C"

    return {
        "signal": "exhaustion_hammer",
        "date": latest.date,
        "recent_high": recent_high,
        "pullback_pct": round(pullback_pct, 2),
        "prior_low": prior_low,
        "lower_wick_pct": round(lw, 1),
        "upper_wick_pct": round(uw, 1),
        "wick_to_body": round(w2b, 2),
        "close_location_pct": round(loc, 1),
        "volume_ratio": round(vol_ratio, 2),
        "stop": latest.low,
        "risk_pct_to_stop": round((latest.close - latest.low) / latest.close * 100, 2),
        "score": score,
        "grade": grade,
    }
