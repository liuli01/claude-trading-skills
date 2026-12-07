"""外盘信号数学模块：美股隔夜 + 亚太早盘 → 合成外盘情绪信号。

纯计算、无 I/O，便于离线单测。所有百分比为 float；无法计算时返回 None。
"""

from __future__ import annotations

# 阈值（百分比）
_US_TECH_LED_SELLOFF = -2.0   # 纳指跌幅 <= -2% 视为科技领跌
_US_BROAD_SOFT = -0.5          # 三指数中位数跌幅阈值
_ASIA_PANIC = -1.5             # 日韩任一大跌阈值
_ASIA_SOFT = -0.3              # 日韩最弱跌幅阈值


def pct_change(prev: float, last: float) -> float | None:
    """(last/prev - 1) * 100；prev 无效时返回 None。"""
    if prev is None or last is None:
        return None
    if prev <= 0:
        return None
    return (last / prev - 1) * 100


def _worst(stats: list[dict]) -> dict | None:
    """跌幅最深（pct 最小）的一行。"""
    valid = [s for s in stats if isinstance(s.get("pct"), (int, float))]
    return min(valid, key=lambda s: s["pct"]) if valid else None


def us_overnight(stats: list[dict]) -> dict:
    """美股三大指数隔夜信号。

    RISK_ON   : 三指数整体上涨（中位数 >= 0）
    SOFT_OFF  : 整体温和下跌，无科技领跌
    RISK_OFF  : 科技领跌（纳指 <= -2%）或整体深跌
    """
    pcts = [s["pct"] for s in stats if isinstance(s.get("pct"), (int, float))]
    if not pcts:
        return {"signal": "NEUTRAL", "worst": None}
    worst = _worst(stats)
    med = sorted(pcts)[len(pcts) // 2]
    if med >= 0:
        return {"signal": "RISK_ON", "worst": worst["name"]}
    # 找出纳指
    nasdaq = next((s for s in stats if s.get("symbol") == ".IXIC"), None)
    if nasdaq and isinstance(nasdaq.get("pct"), (int, float)) and nasdaq["pct"] <= _US_TECH_LED_SELLOFF:
        return {"signal": "RISK_OFF", "worst": nasdaq["name"]}
    if med < _US_BROAD_SOFT and any(p <= -1.0 for p in pcts):
        return {"signal": "RISK_OFF", "worst": worst["name"]}
    return {"signal": "SOFT_OFF", "worst": worst["name"]}


def asia_morning(stats: list[dict]) -> dict:
    """日韩等亚太早盘信号（先于 A股开盘）。

    stale=True 的行（数据滞后、非今日早盘）不参与信号判断。
    PANIC   : 任一大跌（<= -1.5%）
    SOFT    : 温和走弱（最弱 <= -0.3%）
    NEUTRAL : 平盘附近
    RISK_ON : 普涨
    """
    valid = [
        s for s in stats
        if isinstance(s.get("pct"), (int, float)) and not s.get("stale")
    ]
    if not valid:
        return {"signal": "NEUTRAL", "worst": None}
    worst = _worst(valid)
    best = max(valid, key=lambda s: s["pct"])
    if any(s["pct"] <= _ASIA_PANIC for s in valid):
        return {"signal": "PANIC", "worst": worst["name"]}
    if worst["pct"] <= _ASIA_SOFT:
        return {"signal": "SOFT", "worst": worst["name"]}
    if all(s["pct"] >= 0 for s in valid) and best["pct"] > 0.5:
        return {"signal": "RISK_ON", "worst": worst["name"]}
    return {"signal": "NEUTRAL", "worst": worst["name"]}


def synthesize(us: dict, asia: dict) -> dict:
    """合成外盘总信号。

    优先级：PANIC 主导 → SELL_BIAS；RISK_OFF 叠加非强 → CAUTIOUS；
    双 RISK_ON → RISK_ON；否则 NEUTRAL。
    """
    a = asia.get("signal", "NEUTRAL")
    u = us.get("signal", "NEUTRAL")
    if a == "PANIC":
        return {"signal": "SELL_BIAS", "us": u, "asia": a}
    if u == "RISK_OFF" and a in ("SOFT", "SOFT_OFF", "RISK_OFF", "NEUTRAL"):
        return {"signal": "CAUTIOUS", "us": u, "asia": a}
    if u == "RISK_ON" and a == "RISK_ON":
        return {"signal": "RISK_ON", "us": u, "asia": a}
    if u == "RISK_ON" or a == "RISK_ON":
        return {"signal": "NEUTRAL", "us": u, "asia": a}
    return {"signal": "NEUTRAL", "us": u, "asia": a}
