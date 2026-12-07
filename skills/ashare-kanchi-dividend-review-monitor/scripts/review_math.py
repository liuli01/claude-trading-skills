"""Kanchi 复盘监控触发（A 股适配）。

T1 分红削减：最新年度 DPS < 上年 ×0.8
T2 股息率过低：现价对应股息率 < 门槛 × 2/3（估值过高，减仓评估）
T3 质量恶化：ROE <8% 或 EPS ≤0
T4 价格破位：现价 < 买点 ×0.9
T5 披露缺失：当期报告未找到

严重度：T1/T3/T4 → REVIEW；T2/T5 → WARN；否则 OK。
"""

from __future__ import annotations

REVIEW_TRIGGERS = ("t1", "t3", "t4")
WARN_TRIGGERS = ("t2", "t5")


def t1_dividend_cut(yearly: dict[int, float]) -> bool:
    if not yearly or len(yearly) < 2:
        return False
    years = sorted(yearly)
    return yearly[years[-1]] < yearly[years[-2]] * 0.8


def t2_yield_low(yield_pct: float | None, floor: float) -> bool:
    return yield_pct is not None and yield_pct < floor * 2 / 3


def t3_quality(roe: float | None, eps: float | None) -> bool:
    if roe is not None and roe < 8:
        return True
    return eps is not None and eps <= 0


def t4_price_breakdown(price: float | None, buy_price: float | None) -> bool:
    return price is not None and buy_price is not None and price < buy_price * 0.9


def t5_report_missing(has_current_report: bool) -> bool:
    return not has_current_report


def severity(triggers: dict[str, bool]) -> str:
    if any(triggers.get(k) for k in REVIEW_TRIGGERS):
        return "REVIEW"
    if any(triggers.get(k) for k in WARN_TRIGGERS):
        return "WARN"
    return "OK"
