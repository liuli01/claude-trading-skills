"""K线几何与评分辅助（移植自 stockbee-momentum-burst-screener）。"""

from __future__ import annotations

from dataclasses import dataclass

LIMIT_THRESHOLD_EPS = 0.003  # 涨停价四舍五入容差


def board_limit_pct(code: str | None) -> float:
    """按板块返回涨停幅度：主板 10%、创业板/科创板 20%、北交所 30%。

    code 为 None（旧调用方不传代码）时按主板 10% 保守处理。
    """
    code = str(code) if code is not None else ""
    if code.startswith(("300", "301", "688")):
        return 0.20
    if code.startswith(("43", "83", "87", "92")):
        return 0.30
    return 0.10


@dataclass
class Bar:
    date: str
    open: float
    close: float
    high: float
    low: float
    volume: float
    amount: float | None = None  # 成交额（元）；腾讯源日线缺失为 None


def close_location_pct(bar: Bar) -> float:
    """收盘位置：收盘在当日振幅中的位置（0=最低，100=最高）。"""
    day_range = bar.high - bar.low
    if day_range <= 0:
        return 50.0
    return ((bar.close - bar.low) / day_range) * 100.0


def lower_wick_pct(bar: Bar) -> float:
    """下影线占振幅比例 %。"""
    day_range = bar.high - bar.low
    if day_range <= 0:
        return 0.0
    return (min(bar.open, bar.close) - bar.low) / day_range * 100.0


def upper_wick_pct(bar: Bar) -> float:
    """上影线占振幅比例 %。"""
    day_range = bar.high - bar.low
    if day_range <= 0:
        return 0.0
    return (bar.high - max(bar.open, bar.close)) / day_range * 100.0


def wick_to_body(bar: Bar) -> float | None:
    """下影线 / 实体；实体为 0 返回 None。"""
    body = abs(bar.close - bar.open)
    if body <= 0:
        return None
    return (min(bar.open, bar.close) - bar.low) / body


def risk_distance_score(risk_pct_to_stop: float) -> int:
    """止损距离评分（美股原值）：≤2.5→15, ≤4→12, ≤6→8, ≤8→5, ≤10→2, 其余→0。"""
    if risk_pct_to_stop <= 0:
        return 0
    if risk_pct_to_stop <= 2.5:
        return 15
    if risk_pct_to_stop <= 4.0:
        return 12
    if risk_pct_to_stop <= 6.0:
        return 8
    if risk_pct_to_stop <= 8.0:
        return 5
    if risk_pct_to_stop <= 10.0:
        return 2
    return 0
