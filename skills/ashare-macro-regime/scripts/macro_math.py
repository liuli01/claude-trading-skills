"""A股宏观 Regime：六因子投票（趋势/大小盘/成长价值/利率/期限利差/量能）。

每个因子输出 +1（宽松/进攻）、0（中性）、-1（收紧/防守）；
合计 ≥3 → RISK_ON，≤-3 → RISK_OFF，其余 NEUTRAL。
"""

from __future__ import annotations

import numpy as np


def _chg(values: np.ndarray, window: int = 20) -> float | None:
    v = np.asarray(values, float)
    v = v[~np.isnan(v)]
    if len(v) <= window or v[-window - 1] <= 0:
        return None
    return float(v[-1] / v[-window - 1] - 1)


def trend_state(closes: np.ndarray, ma_window: int = 200) -> int:
    c = np.asarray(closes, float)
    if len(c) < ma_window:
        return 0
    return 1 if c[-1] > float(np.mean(c[-ma_window:])) else -1


def ratio_state(a: np.ndarray, b: np.ndarray, window: int = 20, threshold: float = 0.02) -> int:
    """比值的 window 日变化。a、b 按日期对齐（调用方保证等长）。"""
    x = np.asarray(a, float)
    y = np.asarray(b, float)
    n = min(len(x), len(y))
    if n <= window:
        return 0
    x, y = x[-n:], y[-n:]
    mask = y > 0
    if not mask.any():
        return 0
    ratio = x / y
    chg = _chg(ratio, window)
    if chg is None:
        return 0
    if chg >= threshold:
        return 1
    if chg <= -threshold:
        return -1
    return 0


def rate_state(yields: np.ndarray, window: int = 20, threshold_bp: float = 10.0) -> int:
    """收益率 window 日变化（bp）。下行→+1，上行→-1。"""
    v = np.asarray(yields, float)
    v = v[~np.isnan(v)]
    if len(v) <= window:
        return 0
    change_bp = (v[-1] - v[-window - 1]) * 100
    if change_bp <= -threshold_bp:
        return 1
    if change_bp >= threshold_bp:
        return -1
    return 0


def volume_state(
    amounts: np.ndarray, short: int = 20, long: int = 120, high: float = 1.1, low: float = 0.9
) -> int:
    a = np.asarray(amounts, float)
    a = a[~np.isnan(a)]
    if len(a) < long:
        return 0
    ratio = float(a[-short:].mean()) / float(a[-long:].mean())
    if ratio >= high:
        return 1
    if ratio <= low:
        return -1
    return 0


def composite_regime(states: dict[str, int]) -> dict:
    score = int(sum(states.values()))
    if score >= 3:
        regime = "RISK_ON"
    elif score <= -3:
        regime = "RISK_OFF"
    else:
        regime = "NEUTRAL"
    return {"score": score, "regime": regime, "components": states}


def advice(regime: str) -> str:
    return {
        "RISK_ON": "宏观偏进攻：可提高成长/小盘暴露，闸门允许下逐步加仓。",
        "NEUTRAL": "宏观中性：按闸门与主题轮动执行，不额外加杠杆。",
        "RISK_OFF": "宏观偏防守：降低成长暴露，优先红利/低波，控制总仓位。",
    }.get(regime, "")
