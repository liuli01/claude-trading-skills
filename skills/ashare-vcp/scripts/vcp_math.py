"""VCP（波动收缩形态）数学：趋势模板、摆动点、收缩段、量能枯竭与评分。

趋势模板（Minervini 简化）：收盘 > MA50 > MA150 > MA200、MA200 上行、
距 52 周高 ≤25%、高于 52 周低 ≥30%、相对强度分位 ≥70。
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def moving_average(values: np.ndarray, n: int) -> np.ndarray:
    v = np.asarray(values, float)
    if len(v) < n:
        return np.array([])
    kernel = np.ones(n) / n
    return np.convolve(v, kernel, mode="valid")


def trend_template(closes: np.ndarray, rs_percentile: float | None) -> dict:
    c = np.asarray(closes, float)
    fails: list[str] = []
    if len(c) < 220:
        return {"ok": False, "fail_reasons": ["历史数据不足 220 根"], "checks": {}}
    ma50 = float(np.mean(c[-50:]))
    ma150 = float(np.mean(c[-150:]))
    ma200 = float(np.mean(c[-200:]))
    ma200_prev = float(np.mean(c[-221:-21]))
    high_52w = float(np.max(c[-250:]))
    low_52w = float(np.min(c[-250:]))
    checks = {
        "price_above_ma50": c[-1] > ma50,
        "ma50_above_ma150": ma50 > ma150,
        "ma150_above_ma200": ma150 > ma200,
        "ma200_rising": ma200 > ma200_prev,
        "near_52w_high": c[-1] >= 0.75 * high_52w,
        "above_52w_low": c[-1] >= 1.30 * low_52w,
        "rs_strong": rs_percentile is not None and rs_percentile >= 70,
    }
    if not checks["price_above_ma50"]:
        fails.append("价格低于 MA50")
    if not checks["ma50_above_ma150"]:
        fails.append("MA50 低于 MA150")
    if not checks["ma150_above_ma200"]:
        fails.append("MA150 低于 MA200")
    if not checks["ma200_rising"]:
        fails.append("MA200 未上行")
    if not checks["near_52w_high"]:
        fails.append("距 52 周高超过 25%")
    if not checks["above_52w_low"]:
        fails.append("距 52 周低不足 30%")
    if not checks["rs_strong"]:
        fails.append("RS 分位 < 70")
    return {"ok": not fails, "fail_reasons": fails, "checks": checks}


def find_swings(closes: np.ndarray, window: int = 4) -> list[dict]:
    """局部高/低交替摆动点（强弱去重）。"""
    c = np.asarray(closes, float)
    raw: list[dict] = []
    for i in range(window, len(c) - window):
        seg = c[i - window : i + window + 1]
        if c[i] == seg.max() and c[i] > seg.min():
            raw.append({"idx": i, "price": float(c[i]), "kind": "high"})
        elif c[i] == seg.min() and c[i] < seg.max():
            raw.append({"idx": i, "price": float(c[i]), "kind": "low"})
    swings: list[dict] = []
    for s in raw:
        if not swings or swings[-1]["kind"] != s["kind"]:
            swings.append(s)
        else:
            last = swings[-1]
            better = (
                (s["price"] > last["price"])
                if s["kind"] == "high"
                else (s["price"] < last["price"])
            )
            if better:
                swings[-1] = s
    return swings


def find_contractions(swings: list[dict]) -> list[dict]:
    """高 → 下一低的回撤段（深度 %）。"""
    out: list[dict] = []
    for i, s in enumerate(swings[:-1]):
        if s["kind"] != "high":
            continue
        nxt = swings[i + 1]
        if nxt["kind"] != "low" or s["price"] <= 0:
            continue
        depth = (s["price"] - nxt["price"]) / s["price"] * 100
        out.append(
            {
                "start_idx": s["idx"],
                "end_idx": nxt["idx"],
                "depth_pct": round(depth, 2),
                "high": s["price"],
                "low": nxt["price"],
            }
        )
    return out


def recent_contractions(
    closes: np.ndarray, lookback: int = 80, max_contractions: int = 3
) -> list[dict]:
    """只看最近 lookback 根内的摆动点，取最后 max_contractions 段收缩。

    全历史摆动会把一年前的大回撤当成 VCP 的一部分，买点会指向老高点；
    VCP 底座通常只有数周到数月，限定窗口更贴近形态定义。
    """
    swings = find_swings(closes)
    cutoff = len(closes) - lookback
    recent = [s for s in swings if s["idx"] >= cutoff]
    return find_contractions(recent)[-max_contractions:]


def is_shrinking(contractions: list[dict]) -> bool:
    depths = [c["depth_pct"] for c in contractions]
    return len(depths) >= 2 and all(b <= a for a, b in zip(depths, depths[1:]))


def volume_dryup(bars: pd.DataFrame, contractions: list[dict], ratio: float = 0.7) -> bool:
    """最后一次收缩段的均量 ≤ 首段均量 × ratio。"""
    if not contractions:
        return False
    vols = bars["volume_lots"].astype(float)

    def seg_mean(c: dict) -> float:
        seg = vols.iloc[c["start_idx"] : c["end_idx"] + 1]
        return float(seg.mean()) if len(seg) else 0.0

    first, last = seg_mean(contractions[0]), seg_mean(contractions[-1])
    return first > 0 and last <= first * ratio


def pivot_price(contractions: list[dict]) -> float | None:
    """最近一次收缩的高点（买点参考）。"""
    return contractions[-1]["high"] if contractions else None


def score_vcp(
    trend_ok: bool,
    contraction_count: int,
    shrinking: bool,
    dryup: bool,
    depth_final_pct: float | None,
    distance_to_pivot_pct: float | None,
) -> dict:
    scores = {
        "trend": 30 if trend_ok else 0,
        "contractions": 20
        if contraction_count >= 3
        else 13
        if contraction_count == 2
        else 6
        if contraction_count == 1
        else 0,
        "shrinking": 15 if shrinking else 0,
        "dryup": 15 if dryup else 0,
        "tightness": 10
        if depth_final_pct is not None and depth_final_pct <= 5
        else 5
        if depth_final_pct is not None and depth_final_pct <= 8
        else 0,
        "proximity": 10
        if distance_to_pivot_pct is not None and distance_to_pivot_pct <= 3
        else 5
        if distance_to_pivot_pct is not None and distance_to_pivot_pct <= 8
        else 0,
    }
    total = sum(scores.values())
    grade = "A" if total >= 70 else "B" if total >= 55 else "C"
    return {"scores": scores, "total": total, "grade": grade}
