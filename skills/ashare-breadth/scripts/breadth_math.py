"""市场宽度数学：均线上方占比、涨跌家数、新高新低、综合宽度评分。

输入为 {code: 收盘序列}（至少 250 根用于 52 周口径）。所有指标都是样本内统计，
样本由调用方决定（默认流动性前 N 只）。
"""

from __future__ import annotations

import numpy as np


def pct_above_ma(members: dict[str, np.ndarray], window: int) -> float:
    """收盘价高于自身 MA(window) 的成员占比（%）。数据不足的成员跳过。"""
    total = above = 0
    for closes in members.values():
        c = np.asarray(closes, float)
        if len(c) < window:
            continue
        total += 1
        if c[-1] > float(np.mean(c[-window:])):
            above += 1
    return round(above / total * 100, 1) if total else 0.0


def advance_decline(changes: list[float]) -> dict:
    """涨跌家数与比值（涨/跌）。"""
    adv = sum(1 for c in changes if c > 0)
    dec = sum(1 for c in changes if c < 0)
    unch = len(changes) - adv - dec
    ratio = round(adv / dec, 2) if dec else float(adv)
    return {"advancers": adv, "decliners": dec, "unchanged": unch, "ratio": ratio}


def new_high_low(members: dict[str, np.ndarray], n: int = 250) -> dict:
    """窗口内创新高/新低成员数（平坦序列两者都不算）。"""
    highs = lows = 0
    for closes in members.values():
        c = np.asarray(closes, float)
        if len(c) < n:
            continue
        window = c[-n:]
        hi, lo, last = float(window.max()), float(window.min()), float(c[-1])
        if hi == lo:
            continue
        if last >= hi * (1 - 1e-9):
            highs += 1
        elif last <= lo * (1 + 1e-9):
            lows += 1
    return {"new_highs": highs, "new_lows": lows}


def _band(value: float, thresholds: list[tuple[float, int]], floor: int) -> int:
    for threshold, points in thresholds:
        if value >= threshold:
            return points
    return floor


def breadth_score(
    pct20: float, pct50: float, pct200: float, ad_ratio: float, new_highs: int, new_lows: int
) -> dict:
    """综合宽度分 0-100：MA20 15 + MA50 30 + MA200 25 + 涨跌比 15 + 新高新低 15。"""
    s20 = _band(pct20, [(70, 15), (50, 11), (30, 6)], 2)
    s50 = _band(pct50, [(70, 30), (50, 22), (30, 12)], 4)
    s200 = _band(pct200, [(65, 25), (45, 18), (25, 10)], 3)
    s_ad = _band(ad_ratio, [(2.0, 15), (1.0, 10), (0.5, 6)], 2)
    total_hl = new_highs + new_lows
    hl_ratio = new_highs / total_hl if total_hl else 0.5
    s_hl = _band(hl_ratio, [(0.7, 15), (0.5, 10), (0.3, 6)], 2)
    score = s20 + s50 + s200 + s_ad + s_hl
    return {
        "score": score,
        "level": classify_level(score),
        "components": {"ma20": s20, "ma50": s50, "ma200": s200, "ad": s_ad, "high_low": s_hl},
        "new_high_low_ratio": round(hl_ratio, 3),
    }


def classify_level(score: float) -> str:
    if score >= 75:
        return "STRONG"
    if score >= 50:
        return "NEUTRAL"
    if score >= 30:
        return "WEAK"
    return "PANIC"
