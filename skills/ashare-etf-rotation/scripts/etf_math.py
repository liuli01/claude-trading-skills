"""ETF 轮动数学：区间收益、均线位置、信号分类、攻防轮动与排名。

信号：
- LEADING：20 日 >0 且在 MA20、MA50 上方
- EMERGING：20 日 >0 但未站上 MA50（窄基/早期）
- FADING：20 日 ≤0 但 60 日 >0（长多短弱）
- WEAK：其余
轮动：进攻/防御桶 20 日收益中位数之差 > +1% → RISK_ON，< −1% → RISK_OFF，其余 NEUTRAL。
排名：0.5×z(20日) + 0.3×z(60日) + 0.2×z(60日超额)。
"""

from __future__ import annotations

import numpy as np


def metrics(closes: np.ndarray, high_window: int = 250) -> dict:
    c = np.asarray(closes, float)
    if len(c) < 61:
        return {}
    ma20 = float(np.mean(c[-20:])) if len(c) >= 20 else None
    ma50 = float(np.mean(c[-50:])) if len(c) >= 50 else None
    hi = float(np.max(c[-high_window:]))
    return {
        "r20": round((c[-1] / c[-21] - 1) * 100, 2) if c[-21] > 0 else None,
        "r60": round((c[-1] / c[-61] - 1) * 100, 2) if c[-61] > 0 else None,
        "r120": round((c[-1] / c[-121] - 1) * 100, 2) if len(c) >= 121 and c[-121] > 0 else None,
        "above_ma20": bool(ma20 is not None and c[-1] > ma20),
        "above_ma50": bool(ma50 is not None and c[-1] > ma50),
        "drawdown_from_high": round((c[-1] / hi - 1) * 100, 2) if hi > 0 else None,
    }


def classify(r20: float | None, above_ma20: bool, above_ma50: bool, r60: float | None = 0.0) -> str:
    if r20 is None:
        return "WEAK"
    if r20 > 0 and (r60 or 0) > 0 and above_ma20 and above_ma50:
        return "LEADING"
    if r20 > 0:
        return "EMERGING"
    if (r60 or 0) > 0:
        return "FADING"
    return "WEAK"


def _median(values: list[float]) -> float | None:
    vals = [v for v in values if v is not None]
    return round(float(np.median(vals)), 2) if vals else None


def rotation(stats: list[dict], threshold: float = 1.0) -> dict:
    off = [s["r20"] for s in stats if s.get("bucket") == "offensive"]
    dfn = [s["r20"] for s in stats if s.get("bucket") == "defensive"]
    o, d = _median(off), _median(dfn)
    spread = round(o - d, 2) if o is not None and d is not None else None
    regime = "NEUTRAL"
    if spread is not None:
        if spread > threshold:
            regime = "RISK_ON"
        elif spread < -threshold:
            regime = "RISK_OFF"
    return {"offensive_r20": o, "defensive_r20": d, "spread": spread, "regime": regime}


def _z(values: list[float | None]) -> list[float]:
    arr = np.array([v if v is not None else 0.0 for v in values], float)
    sd = float(np.std(arr))
    if sd <= 1e-12:
        return [0.0] * len(values)
    return list((arr - float(np.mean(arr))) / sd)


def rank(rows: list[dict]) -> list[dict]:
    if not rows:
        return []
    z20 = _z([r.get("r20") for r in rows])
    z60 = _z([r.get("r60") for r in rows])
    zex = _z([r.get("excess60") for r in rows])
    for i, r in enumerate(rows):
        r["score"] = round(0.5 * z20[i] + 0.3 * z60[i] + 0.2 * zex[i], 3)
    return sorted(rows, key=lambda r: -r["score"])
