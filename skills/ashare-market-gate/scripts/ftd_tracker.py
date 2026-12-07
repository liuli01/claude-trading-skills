"""FTD 跟进日状态机（欧奈尔/IBD 规则，A股适配简化版）。

移植自 skills/ftd-detector/scripts/rally_tracker.py，保留核心语义：
- 回调确认：收盘较最近最高收盘回撤 >= 3% 且其间 >= 3 个下跌收盘
- Day 1：回调中首个上涨收盘，或收盘严格位于当日振幅上半区（可创新低）
- 反弹失败：盘中最低价 < 参考低点（回调段最低最低价，Day1 冻结）；持平不算跌破
- FTD：第 4-10 天，单日涨幅 >= 阈值（分指数配置）且成交量 > 前一日
- 第 11 天无 FTD → RALLY_FAILED（过期当日不可为 Day1，自该日起重新武装）
- FTD_CONFIRMED 后：创新高（超回调前峰值收盘）→ UPTREND_RESUMED；
  最低价跌破参考低点 → FTD_INVALIDATED；自峰值回撤 >= 10% → 重回 CORRECTION

与美股版的差异（有意简化）：
- 无半日交易日历，量参考固定为前一交易日
- 无环境变量调参；阈值集中在常量
- under_pressure 由调用方结合派发日计数/MA50 合成，不在本模块
"""

from __future__ import annotations

import pandas as pd

MIN_CORRECTION_PCT = 3.0  # 回调确认最小回撤 %
MIN_DOWN_DAYS = 3  # 回调确认最少下跌收盘数
FTD_DAY_START = 4
FTD_DAY_END = 10
DEEP_CORRECTION_PCT = 10.0  # 确认后自峰值回撤重回回调的阈值 %
_PCT_EPS = 1e-9


def track_ftd(bars: pd.DataFrame, ftd_gain_pct: float) -> dict:
    """前向回放K线，返回最终状态。bars 需含 date/close/high/low/volume，升序。"""
    closes = bars["close"].to_numpy(dtype=float)
    highs = bars["high"].to_numpy(dtype=float)
    lows = bars["low"].to_numpy(dtype=float)
    vols = bars["volume"].to_numpy(dtype=float)
    dates = bars["date"].astype(str).tolist()
    n = len(bars)
    if n < 2:
        return {
            "state": "NO_SIGNAL",
            "rally_day": None,
            "ftd_date": None,
            "correction_depth_pct": None,
            "reference_low": None,
            "ftd_low": None,
            "peak_close": None,
        }

    state = "NO_SIGNAL"
    peak_close = float(closes[0])
    peak_i = 0
    down_days = 0
    in_correction = False
    correction_peak: float | None = None
    seg_start = 0
    rally_day = 0
    reference_low: float | None = None
    ftd_date: str | None = None
    ftd_low: float | None = None
    post_ftd_peak: float | None = None

    for i in range(1, n):
        c, pc = float(closes[i]), float(closes[i - 1])
        up_close = c > pc
        # 浮点容差：对称上下影时 midpoint==close，加 eps 防止噪声误判为上半区
        upper_half = highs[i] > lows[i] and c > (highs[i] + lows[i]) / 2 + abs(c) * _PCT_EPS

        if state in ("FTD_CONFIRMED", "UPTREND_RESUMED"):
            post_ftd_peak = max(post_ftd_peak, c)
            if state == "FTD_CONFIRMED" and correction_peak is not None and c > correction_peak:
                state = "UPTREND_RESUMED"
            if reference_low is not None and lows[i] < reference_low:
                state = "FTD_INVALIDATED"  # 跌破反弹低点 → 失效，重新武装
                in_correction = True
                seg_start = i
                rally_day = 0
                continue
            if c <= post_ftd_peak * (1 - DEEP_CORRECTION_PCT / 100):
                state = "CORRECTION"  # 深度回撤 → 新回调
                in_correction = True
                correction_peak = post_ftd_peak
                peak_close = c
                down_days = 0
                seg_start = i
                rally_day = 0
                continue
            continue

        if not in_correction:
            if c > peak_close:
                peak_close = c
                peak_i = i
                down_days = 0
            elif c < pc:
                down_days += 1
            if c <= peak_close * (1 - MIN_CORRECTION_PCT / 100) and down_days >= MIN_DOWN_DAYS:
                in_correction = True
                correction_peak = peak_close
                seg_start = peak_i
                state = "CORRECTION"
                # 同一根K线可立即成为 Day1（上半区收盘），故不 continue
            else:
                continue

        # in_correction：等待/进行反弹尝试
        if correction_peak is not None and c > correction_peak:
            # 无 FTD 直接创新高 → 上升趋势恢复
            state = "UPTREND_RESUMED"
            in_correction = False
            post_ftd_peak = c
            continue

        if rally_day == 0:
            if up_close or upper_half:
                rally_day = 1
                reference_low = float(lows[seg_start : i + 1].min())
                state = "RALLY_ATTEMPT"
        else:
            if reference_low is not None and lows[i] < reference_low:
                state = "RALLY_FAILED"  # 跌破参考低点；本日不可为 Day1
                seg_start = i
                rally_day = 0
                continue
            rally_day += 1
            if rally_day > FTD_DAY_END:
                state = "RALLY_FAILED"  # 第 11 天无 FTD → 过期，重新武装
                seg_start = i
                rally_day = 0
                continue
            if rally_day >= FTD_DAY_START and state == "RALLY_ATTEMPT":
                state = "FTD_WINDOW"  # 第 4-10 天进入 FTD 窗口
            if FTD_DAY_START <= rally_day <= FTD_DAY_END:
                gain = (c / pc - 1) * 100 if pc > 0 else 0.0
                if gain >= ftd_gain_pct - _PCT_EPS and vols[i] > vols[i - 1]:
                    state = "FTD_CONFIRMED"
                    ftd_date = dates[i]
                    ftd_low = float(lows[i])
                    post_ftd_peak = c
                    in_correction = False

    # 报告用：当前相对相关峰值的回撤深度
    ref_peak = (
        post_ftd_peak
        if state in ("FTD_CONFIRMED", "UPTREND_RESUMED")
        else (correction_peak if in_correction else peak_close)
    )
    depth = round((float(closes[-1]) / ref_peak - 1) * 100, 2) if ref_peak else None

    return {
        "state": state,
        "rally_day": rally_day if rally_day > 0 else None,
        "ftd_date": ftd_date,
        "correction_depth_pct": depth,
        "reference_low": reference_low,
        "ftd_low": ftd_low,
        "peak_close": ref_peak,
    }
