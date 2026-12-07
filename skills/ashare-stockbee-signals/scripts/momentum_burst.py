"""动量爆发信号（移植 stockbee-momentum-burst-screener，A股板块化改造）。

评估最新一根日线是否构成 Stockbee 式动量爆发买点：
- 触发：板块分档突破（主板 7% / 创业板·科创 10%）/ 日内实体突破 / 区间扩张 / 涨停封板
- 量能：相对 20 日均量 ≥2×（还原美股原版 volume_ratio_20d，替代弱"环比前日"）
- 否决：近5日崩溃、弱势收盘、止损过宽、炸板（盘中触涨停但收盘回落）
- 评分：触发分 + 收盘质量分 + 风险距离分 → A/B/C/D 评级（阈值未回测校准）

改造动机（见回测）：美股 4% 阈值在 A 股 10%/20% 限幅下噪声过大（信号泛滥、edge 为零），
且量能"环比前日"过弱；故阈值按板块分档、量能改相对 20 日均量、并引入涨跌停语义。
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
from stockbee_core import (
    LIMIT_THRESHOLD_EPS,
    Bar,
    board_limit_pct,
    close_location_pct,
    risk_distance_score,
)


@dataclass(frozen=True)
class BurstParams:
    main_board_pct: float = 7.0  # 主板突破阈值（4% 在 10% 限幅下噪声过大，上调至 7%）
    gem_pct: float = 10.0  # 创业板/科创板突破阈值（20% 限幅下用 10%）
    body_pct: float = 3.0  # 日内实体涨幅阈值（美股 dollar breakout $0.90 的A股换算）
    max_prev_gain_for_range: float = 2.0
    min_volume_lots: float = 50000  # 量能地板（手）
    min_volume_ratio_20d: float = 2.0  # 量能相对 20 日均量爆发倍数（还原美股原版）
    big_amount_yuan: float = 1e8  # 大成交额标签阈值（腾讯源无成交额时跳过）
    breakdown_lookback: int = 5  # 崩溃日回溯窗口
    breakdown_pct: float = -4.0  # 崩溃日跌幅阈值
    max_risk_pct: float = 10.0  # 止损距离上限
    min_close_location: float = 50.0  # 弱势收盘位置否决线


def _to_bar(row) -> Bar:
    amount = row.get("amount")
    return Bar(
        date=str(row["date"]),
        open=float(row["open"]),
        close=float(row["close"]),
        high=float(row["high"]),
        low=float(row["low"]),
        volume=float(row["volume_lots"]),
        amount=float(amount) if pd.notna(amount) and amount is not None else None,
    )


def _breakout_pct(board_pct: float, params: BurstParams) -> float:
    """按板块涨停幅度选突破阈值：创业板/科创/北交所（20%+）用 gem_pct，其余用主板阈值。"""
    return params.gem_pct if board_pct >= 0.20 else params.main_board_pct


def evaluate_burst(
    bars: pd.DataFrame,
    params: BurstParams = BurstParams(),
    code: str | None = None,
) -> dict | None:
    """评估最新一根日线。返回信号 dict 或 None（无触发/被否决/数据不足）。

    code 用于判定板块涨停幅度（主板 10% / 创业·科创 20%），进而决定突破阈值与涨停语义；
    缺省按主板处理。
    """
    if len(bars) < 4:
        return None
    latest = _to_bar(bars.iloc[-1])
    prev = _to_bar(bars.iloc[-2])
    prior_2 = _to_bar(bars.iloc[-3])

    prev_close = prev.close
    board_pct = board_limit_pct(code)
    breakout_pct = _breakout_pct(board_pct, params)
    day_gain_pct = (latest.close / prev_close - 1) * 100 if prev_close > 0 else 0.0
    body_gain_pct = (latest.close / latest.open - 1) * 100 if latest.open > 0 else 0.0
    current_range = latest.high - latest.low
    prior_ranges = [
        float(bars.iloc[-2]["high"] - bars.iloc[-2]["low"]),
        float(bars.iloc[-3]["high"] - bars.iloc[-3]["low"]),
        float(bars.iloc[-4]["high"] - bars.iloc[-4]["low"]),
    ]
    prior_range_max = max(prior_ranges)
    prev_day_gain_pct = (prev.close / prior_2.close - 1) * 100 if prior_2.close > 0 else 0.0

    volume_floor_ok = latest.volume >= params.min_volume_lots
    # 相对 20 日均量的量能爆发（还原美股原版 volume_ratio_20d）
    hist = bars.iloc[-21:-1]
    avg_vol_20 = float(hist["volume_lots"].mean()) if len(hist) > 0 else 0.0
    volume_ratio_20d = latest.volume / avg_vol_20 if avg_vol_20 > 0 else 0.0
    volume_expanded = volume_ratio_20d >= params.min_volume_ratio_20d

    # 涨停语义：封板收盘 = A 股最强动量信号；盘中触涨停但收盘回落 = 炸板（弱）
    limit_price = round(prev_close * (1 + board_pct), 2)
    touched_limit = latest.high >= limit_price - LIMIT_THRESHOLD_EPS
    closed_at_limit = latest.close >= limit_price - LIMIT_THRESHOLD_EPS

    triggers: list[str] = []
    if day_gain_pct >= breakout_pct and volume_expanded and volume_floor_ok:
        triggers.append("4pct_breakout")
    if body_gain_pct >= params.body_pct and volume_floor_ok:
        triggers.append("body_breakout")
    if (
        current_range > prior_range_max
        and prev_day_gain_pct <= params.max_prev_gain_for_range
        and volume_expanded
        and volume_floor_ok
    ):
        triggers.append("range_expansion")
    if latest.amount is not None and latest.amount >= params.big_amount_yuan:
        triggers.append("big_turnover")
    if closed_at_limit:
        triggers.append("limit_up_close")

    if not triggers:
        return None

    # 否决过滤器
    if touched_limit and not closed_at_limit:
        return None  # limit_up_failed：炸板（盘中触涨停但收盘未封住）
    loc = close_location_pct(latest)
    if loc < params.min_close_location:
        return None  # weak_close_location
    stop = latest.low
    risk_pct = (latest.close - stop) / latest.close * 100 if latest.close > 0 else 0.0
    if risk_pct > params.max_risk_pct:
        return None  # risk_too_wide
    closes = bars["close"].to_numpy(dtype=float)
    lookback = min(params.breakdown_lookback, len(bars) - 1)
    for j in range(len(bars) - 1 - lookback, len(bars) - 1):
        if j >= 1 and (closes[j] / closes[j - 1] - 1) * 100 <= params.breakdown_pct:
            return None  # recent_breakdown

    # 评分（触发分沿用美股；收盘质量分档为A股自定义，未校准）
    score = 0
    if "limit_up_close" in triggers:
        score += 16
    if "4pct_breakout" in triggers:
        score += 14 + (3 if day_gain_pct >= 7 else 0)
    if "range_expansion" in triggers:
        score += 10
    if "body_breakout" in triggers:
        score += 8
    if "big_turnover" in triggers:
        score += 2
    if loc >= 80:  # 收盘质量分（A股自定义分档，未校准）：≥80→10 / ≥65→6 / 其余→3
        score += 10
    elif loc >= 65:
        score += 6
    else:
        score += 3
    score += risk_distance_score(risk_pct)

    grade = "A" if score >= 30 else "B" if score >= 20 else "C" if score >= 10 else "D"
    primary_order = ["limit_up_close", "4pct_breakout", "range_expansion", "body_breakout", "big_turnover"]
    primary = next((t for t in primary_order if t in triggers), "none")

    return {
        "signal": "momentum_burst",
        "date": latest.date,
        "triggers": triggers,
        "primary": primary,
        "day_gain_pct": round(day_gain_pct, 2),
        "body_gain_pct": round(body_gain_pct, 2),
        "close_location_pct": round(loc, 1),
        "stop": stop,
        "risk_pct_to_stop": round(risk_pct, 2),
        "score": score,
        "grade": grade,
    }
