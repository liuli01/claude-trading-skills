"""派发日（Distribution Day）检测：收盘跌 >= 0.2% 且放量。

移植自 skills/ibd-distribution-day-monitor，A股适配：
- 无半日交易，量参考固定为前一交易日
- 提前失效看最高价（invalidation_price_source="high"）
"""

from __future__ import annotations

import pandas as pd
from models import DDRecord

MIN_DECLINE_PCT = -0.2  # 收盘跌幅阈值（百分数，含等于）
EXPIRY_SESSIONS = 25  # 派发日保留窗口（交易日）
INVALIDATION_GAIN_PCT = 5.0  # 指数最高价较 DD 收盘反弹 5% 即失效
_PCT_EPS = 1e-9  # 浮点容差：104.00 -> 103.96 这类恰好踩线的值


def detect_distribution_days(bars: pd.DataFrame) -> list[DDRecord]:
    """检测全部派发日并标注状态。bars 需含 date/close/high/volume，按日期升序。"""
    records: list[DDRecord] = []
    closes = bars["close"].to_numpy(dtype=float)
    highs = bars["high"].to_numpy(dtype=float)
    vols = bars["volume"].to_numpy(dtype=float)
    dates = bars["date"].astype(str).tolist()
    n = len(bars)

    for i in range(1, n):
        if closes[i - 1] <= 0:
            continue
        pct = (closes[i] / closes[i - 1] - 1) * 100
        if pct <= MIN_DECLINE_PCT + _PCT_EPS and vols[i] > vols[i - 1]:
            records.append(
                DDRecord(
                    date=dates[i],
                    close=float(closes[i]),
                    pct_change=round(float(pct), 4),
                    volume=float(vols[i]),
                    prev_volume=float(vols[i - 1]),
                    age_sessions=n - 1 - i,
                )
            )

    for rec in records:
        dd_i = n - 1 - rec.age_sessions
        # 提前失效：之后任一交易日最高价 >= DD收盘 × 1.05
        threshold = rec.close * (1 + INVALIDATION_GAIN_PCT / 100)
        if dd_i + 1 < n and (highs[dd_i + 1 :] >= threshold - _PCT_EPS).any():
            rec.status = "invalidated"
            rec.removal_reason = "rally_5pct"
        elif rec.age_sessions >= EXPIRY_SESSIONS:
            rec.status = "expired"
            rec.removal_reason = "expired_25_sessions"
    return records


def window_counts(records: list[DDRecord], total_sessions: int) -> dict:
    """活跃派发日在 5/15/25 交易日窗口内的计数。"""
    active = [r for r in records if r.status == "active"]
    return {
        "d5": sum(1 for r in active if r.age_sessions < 5),
        "d15": sum(1 for r in active if r.age_sessions < 15),
        "d25": sum(1 for r in active if r.age_sessions < 25),
    }
