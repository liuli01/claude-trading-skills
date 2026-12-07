"""A股机构流向评分：龙虎榜机构净买、机构持股季度变化、股东户数变化。

权重：龙虎榜 40 / 机构持股 30 / 股东户数 30；缺失成分按可用权重归一化。
等级：STRONG ≥70；NEUTRAL ≥50；WEAK <50。
"""

from __future__ import annotations

WEIGHTS = {"lhb": 40, "institute": 30, "holders": 30}


def score_lhb(net_ratio_pct: float | None) -> int | None:
    """龙虎榜机构净买额占总成交额比（%）。未上榜返回 None。"""
    if net_ratio_pct is None:
        return None
    if net_ratio_pct >= 2:
        return 40
    if net_ratio_pct >= 1:
        return 30
    if net_ratio_pct > 0:
        return 15
    return 0


def score_institute(delta_pp: float | None) -> int | None:
    """机构持股比例增幅（百分点）。无数据返回 None。"""
    if delta_pp is None:
        return None
    if delta_pp >= 1.2:  # 约前 10% 分位（2026Q3 实测）
        return 30
    if delta_pp >= 0.5:  # 约前 30%
        return 20
    if delta_pp >= 0.14:  # 约前 50%
        return 10
    return 0


def score_holders(delta_pct: float | None) -> int | None:
    """股东户数增减比例（%）。户数下降 = 筹码集中。"""
    if delta_pct is None:
        return None
    if delta_pct <= -12:  # 约后 10% 分位（2026Q4 实测）
        return 30
    if delta_pct <= -6:  # 约后 20%
        return 20
    if delta_pct <= -2:  # 约后 30%
        return 10
    return 0


def grade(score: float) -> str:
    if score >= 70:
        return "STRONG"
    if score >= 50:
        return "NEUTRAL"
    return "WEAK"


def composite(lhb: int | None, institute: int | None, holders: int | None) -> dict:
    parts = {"lhb": lhb, "institute": institute, "holders": holders}
    available = [k for k, v in parts.items() if v is not None]
    if not available:
        return {"score": None, "grade": "NA", "components": parts, "available_count": 0}
    total = sum(parts[k] for k in available)
    max_total = sum(WEIGHTS[k] for k in available)
    score = round(total / max_total * 100, 1)
    level = grade(score)
    if len(available) < 2:  # 单一成分证据不足：分数封顶 60、等级封顶 NEUTRAL
        score = min(score, 60.0)
        level = "NEUTRAL"
    return {"score": score, "grade": level, "components": parts, "available_count": len(available)}
