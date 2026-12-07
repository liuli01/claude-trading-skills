"""下跌时长分析核心算法（移植 downtrend-duration-analyzer）。

滚动窗口峰谷检测 → 峰到谷的下跌段（深度≥5%、持续≥3个交易日）→ 时长统计。
A股适配：分组维度用市值分层（快照流通市值），不做板块维度（板块数据需东财）。
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def detect_peaks_troughs(
    prices: pd.DataFrame, peak_window: int = 20
) -> tuple[list[int], list[int]]:
    """滚动窗口检测局部峰/谷，返回索引列表。"""
    closes = prices["close"].to_numpy(dtype=float)
    n = len(closes)
    peaks: list[int] = []
    troughs: list[int] = []
    for i in range(peak_window, n - peak_window):
        window = closes[i - peak_window : i + peak_window + 1]
        if closes[i] == np.max(window):
            peaks.append(i)
        if closes[i] == np.min(window):
            troughs.append(i)
    return peaks, troughs


def find_downtrends(
    prices: pd.DataFrame,
    peaks: list[int],
    troughs: list[int],
    min_depth_pct: float = 5.0,
    min_duration_days: int = 3,
) -> list[dict]:
    """识别峰→其后最深谷的下跌段，过滤深度/时长不足者。"""
    downtrends: list[dict] = []
    closes = prices["close"].to_numpy(dtype=float)
    dates = prices["date"].to_numpy()

    for peak_idx in peaks:
        subsequent = [t for t in troughs if t > peak_idx]
        if not subsequent:
            continue
        next_peaks = [p for p in peaks if p > peak_idx]
        end_idx = next_peaks[0] if next_peaks else len(closes)
        valid = [t for t in subsequent if t < end_idx]
        if not valid:
            continue
        trough_idx = min(valid, key=lambda t: closes[t])
        depth_pct = (closes[trough_idx] / closes[peak_idx] - 1) * 100
        duration = int(trough_idx - peak_idx)
        if abs(depth_pct) < min_depth_pct or duration < min_duration_days:
            continue
        downtrends.append(
            {
                "peak_date": pd.Timestamp(dates[peak_idx]).strftime("%Y-%m-%d"),
                "trough_date": pd.Timestamp(dates[trough_idx]).strftime("%Y-%m-%d"),
                "peak_price": float(closes[peak_idx]),
                "trough_price": float(closes[trough_idx]),
                "duration_days": duration,
                "depth_pct": round(float(depth_pct), 2),
            }
        )
    return downtrends


def compute_statistics(downtrends: list[dict]) -> dict:
    """时长分位数统计。"""
    if not downtrends:
        return {
            "total_downtrends": 0,
            "median_duration_days": 0,
            "mean_duration_days": 0,
            "p25_duration_days": 0,
            "p75_duration_days": 0,
            "p90_duration_days": 0,
        }
    durations = [d["duration_days"] for d in downtrends]
    return {
        "total_downtrends": len(downtrends),
        "median_duration_days": int(np.median(durations)),
        "mean_duration_days": round(float(np.mean(durations)), 1),
        "p25_duration_days": int(np.percentile(durations, 25)),
        "p75_duration_days": int(np.percentile(durations, 75)),
        "p90_duration_days": int(np.percentile(durations, 90)),
    }


def market_cap_tier(float_mv_yi: float | None) -> str:
    """市值分层（A股快照流通市值，单位亿元）。东财板块数据不可用时替代板块维度。"""
    if float_mv_yi is None:
        return "unknown"
    if float_mv_yi < 50:
        return "small"
    if float_mv_yi < 200:
        return "mid"
    return "large"


def group_statistics(downtrends: list[dict]) -> dict:
    """按市值分层分组统计。"""
    groups: dict[str, list[dict]] = {}
    for d in downtrends:
        groups.setdefault(d.get("tier", "unknown"), []).append(d)
    return {tier: compute_statistics(ds) for tier, ds in sorted(groups.items())}
