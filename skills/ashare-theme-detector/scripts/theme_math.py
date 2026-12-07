"""主题强度计算：成员股动量/宽度聚合 → 主题 z 分排序与信号。

信号规则（基于 20 日/60 日收益中位数与 MA50 上方占比）：
- LEADING：20日收益>0 且宽度≥60%（成员半数以上在 MA50 上方）
- EMERGING：20日收益>0 但宽度<60%（窄基领涨，尚未扩散）
- FADING：20日收益≤0 但 60日收益>0（长期向上、短期走弱）
- WEAK：20日与60日收益均≤0
"""

from __future__ import annotations

import numpy as np

MA_WINDOW = 50


def stock_metrics(closes: np.ndarray) -> dict | None:
    """单票 20/60 日收益与 MA50 位置。数据不足 60 根返回 None。"""
    c = np.asarray(closes, float)
    if len(c) < 60 or c[-1] <= 0:
        return None
    ret_20 = float(c[-1] / c[-21] - 1) if len(c) >= 21 and c[-21] > 0 else None
    ret_60 = float(c[-1] / c[-61] - 1) if c[-61] > 0 else None
    ma = float(np.mean(c[-MA_WINDOW:])) if len(c) >= MA_WINDOW else None
    return {
        "ret_20d": ret_20,
        "ret_60d": ret_60,
        "above_ma50": bool(ma is not None and c[-1] > ma),
    }


def theme_metrics(theme: str, members: dict[str, dict]) -> dict | None:
    """主题聚合：收益中位数、宽度、成员数。"""
    valid = [m for m in members.values() if m and m.get("ret_20d") is not None]
    if not valid:
        return None
    ret20 = [m["ret_20d"] for m in valid]
    ret60 = [m["ret_60d"] for m in valid if m.get("ret_60d") is not None]
    breadth = sum(1 for m in valid if m.get("above_ma50")) / len(valid) * 100
    return {
        "theme": theme,
        "count": len(valid),
        "ret_20d_median": round(float(np.median(ret20)), 4),
        "ret_60d_median": round(float(np.median(ret60)), 4) if ret60 else 0.0,
        "breadth_pct": round(breadth, 1),
    }


def classify(stat: dict) -> str:
    r20, r60 = stat["ret_20d_median"], stat["ret_60d_median"]
    breadth = stat["breadth_pct"]
    if r20 > 0 and breadth >= 60:
        return "LEADING"
    if r20 > 0:
        return "EMERGING"
    if r60 > 0:
        return "FADING"
    return "WEAK"


def _z(values: list[float]) -> list[float]:
    arr = np.asarray(values, float)
    sd = float(np.std(arr))
    if sd <= 1e-12:
        return [0.0] * len(values)
    return list((arr - float(np.mean(arr))) / sd)


def rank_themes(stats: list[dict]) -> list[dict]:
    """跨主题 z 归一化打分：0.5·z(20日) + 0.3·z(60日) + 0.2·宽度归一。"""
    if not stats:
        return []
    z20 = _z([s["ret_20d_median"] for s in stats])
    z60 = _z([s["ret_60d_median"] for s in stats])
    for i, s in enumerate(stats):
        breadth_norm = (s["breadth_pct"] - 50.0) / 50.0
        s["score"] = round(0.5 * z20[i] + 0.3 * z60[i] + 0.2 * breadth_norm, 3)
        s["signal"] = classify(s)
    return sorted(stats, key=lambda x: -x["score"])


def bucket_rotation(stats: list[dict], styles: dict[str, str], threshold: float = 0.01) -> dict:
    """进攻 vs 防御风格轮动：两桶 20/60 日收益中位数之差与状态。

    styles 只认 offensive / defensive；未标注的主题不计入。
    spread = 进攻桶 20 日收益中位 − 防御桶 20 日收益中位；
    spread > threshold → RISK_ON；< −threshold → RISK_OFF；否则 NEUTRAL。
    """
    buckets: dict[str, list[dict]] = {"offensive": [], "defensive": []}
    for s in stats:
        style = styles.get(s["theme"])
        if style in buckets:
            buckets[style].append(s)
    out: dict = {}
    for name, items in buckets.items():
        if not items:
            continue
        out[name] = {
            "count": len(items),
            "ret_20d_median": round(float(np.median([i["ret_20d_median"] for i in items])), 4),
            "ret_60d_median": round(float(np.median([i["ret_60d_median"] for i in items])), 4),
            "breadth_median": round(float(np.median([i["breadth_pct"] for i in items])), 1),
        }
    spread = None
    if "offensive" in out and "defensive" in out:
        spread = round(out["offensive"]["ret_20d_median"] - out["defensive"]["ret_20d_median"], 4)
    regime = "NEUTRAL"
    if spread is not None:
        if spread > threshold:
            regime = "RISK_ON"
        elif spread < -threshold:
            regime = "RISK_OFF"
    return {**out, "spread_20d": spread, "regime": regime}


def leaders(members: dict[str, dict], top_n: int = 3) -> list[dict]:
    """主题内 20 日涨幅领先个股。"""
    ranked = sorted(
        ((code, m) for code, m in members.items() if m and m.get("ret_20d") is not None),
        key=lambda kv: -kv[1]["ret_20d"],
    )
    return [{"code": code, **m} for code, m in ranked[:top_n]]
