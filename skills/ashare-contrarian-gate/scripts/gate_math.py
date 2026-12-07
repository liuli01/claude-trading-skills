"""逆向闸门：把「利好不涨」信号与事件后的价格行为合成 READY/WATCH/REJECT。

Shapiro 第 3 步（价格行为确认）的 A 股简化：
- READY：信号 A/B 级 + 价格跌破 MA20 且 MA20 下行（走弱确认）
- WATCH：信号 A/B 级，但价格尚未走弱
- REJECT：事件后创新高（市场消化了利空式反应）或信号 C 级
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def assess_price_action(bars: pd.DataFrame, event_idx: int, ma_window: int = 20) -> dict:
    if bars is None or len(bars) <= max(event_idx + 1, ma_window + 20):
        return {"below_ma20": False, "ma20_declining": False, "new_high_after_event": False}
    closes = bars["close"].to_numpy(float)
    highs = bars["high"].to_numpy(float)
    ma = pd.Series(closes).rolling(ma_window).mean().to_numpy()
    last_ma = float(ma[-1])
    prev_ma = float(ma[-ma_window - 1])
    below = closes[-1] < last_ma
    declining = last_ma < prev_ma
    post_high = float(np.max(highs[event_idx + 1 :])) if event_idx + 1 < len(highs) else 0.0
    pre_high = float(np.max(highs[: event_idx + 1]))
    return {
        "below_ma20": bool(below),
        "ma20_declining": bool(declining),
        "new_high_after_event": bool(post_high > pre_high),
    }


def gate_status(grade: str, action: dict) -> str:
    if grade == "C" or action.get("new_high_after_event"):
        return "REJECT"
    if action.get("below_ma20") and action.get("ma20_declining"):
        return "READY"
    return "WATCH"
