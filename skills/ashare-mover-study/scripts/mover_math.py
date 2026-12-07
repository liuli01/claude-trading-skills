"""涨停研究数学：板别涨停判定、事件后收益、分组统计。

板别涨停幅度：主板 10%、创业板/科创板 20%、北交所 30%。
ST 不在研究范围内（粗筛剔除），避免 5% 涨停口径混淆。
"""

from __future__ import annotations

import pandas as pd

LIMIT_THRESHOLD_EPS = 0.003  # 涨停价四舍五入容差


def board_limit_pct(code: str) -> float:
    code = str(code)
    if code.startswith(("300", "301", "688")):
        return 0.20
    if code.startswith(("43", "83", "87", "92")):
        return 0.30
    return 0.10


def board_label(code: str) -> str:
    pct = board_limit_pct(code)
    if pct == 0.20:
        return "20cm"
    if pct == 0.30:
        return "30cm"
    return "10cm"


def is_limit_up(bars: pd.DataFrame, idx: int, code: str) -> bool:
    if idx < 1 or idx >= len(bars):
        return False
    prev = float(bars["close"].iloc[idx - 1])
    close = float(bars["close"].iloc[idx])
    if prev <= 0:
        return False
    return close / prev - 1 >= board_limit_pct(code) - LIMIT_THRESHOLD_EPS


def limit_up_days(bars: pd.DataFrame, code: str) -> list[int]:
    return [i for i in range(1, len(bars)) if is_limit_up(bars, i, code)]


def forward_outcomes(bars: pd.DataFrame, idx: int, horizon: int = 5) -> dict | None:
    """涨停日后的统计：次日跳空/次日收益/未来 horizon 日最大涨幅与收盘涨幅。"""
    if idx < 0 or idx + 1 >= len(bars):
        return None
    base = float(bars["close"].iloc[idx])
    if base <= 0:
        return None
    nxt = min(idx + 1, len(bars) - 1)
    next_open_gap = float(bars["open"].iloc[nxt]) / base - 1
    next_day_gain = float(bars["close"].iloc[nxt]) / base - 1
    window = bars.iloc[nxt : min(nxt + horizon, len(bars))]
    max_high = float(window["high"].max()) if not window.empty else base
    last_close = float(window["close"].iloc[-1]) if not window.empty else base
    return {
        "next_open_gap": round(next_open_gap, 4),
        "next_day_gain": round(next_day_gain, 4),
        "max_5d_gain": round(max_high / base - 1, 4),
        "close_5d_gain": round(last_close / base - 1, 4),
    }


def aggregate_stats(events: list[dict], group_key: str = "board") -> dict[str, dict]:
    """按分组聚合：事件的次日胜率、平均次日收益、平均最大 5 日涨幅等。"""
    grouped: dict[str, list[dict]] = {}
    for e in events:
        grouped.setdefault(e.get(group_key, "unknown"), []).append(e)
    out: dict[str, dict] = {}
    for key, items in grouped.items():
        n = len(items)
        next_win = sum(1 for e in items if e["next_day_gain"] > 0) / n
        out[key] = {
            "count": n,
            "next_day_win_rate": round(next_win, 3),
            "avg_next_day_gain": round(sum(e["next_day_gain"] for e in items) / n, 4),
            "avg_next_open_gap": round(sum(e["next_open_gap"] for e in items) / n, 4),
            "avg_max_5d_gain": round(sum(e["max_5d_gain"] for e in items) / n, 4),
            "avg_close_5d_gain": round(sum(e["close_5d_gain"] for e in items) / n, 4),
            "max_5d_win_rate": round(sum(1 for e in items if e["max_5d_gain"] > 0) / n, 3),
        }
    return out
