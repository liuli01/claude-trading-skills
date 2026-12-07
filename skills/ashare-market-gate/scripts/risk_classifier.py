"""风险分级与三指数合成。

分级逻辑移植自 skills/ibd-distribution-day-monitor/scripts/risk_classifier.py，
合成规则把 QQQ 成长权重映射为创业板指/科创50（growth 角色）。
"""

from __future__ import annotations

from models import IndexResult

_RISK_ORDER = {"NORMAL": 0, "CAUTION": 1, "HIGH": 2, "SEVERE": 3}

# 分级阈值（美股版默认值，A股沿用；如需调整集中改这里）
CAUTION_D25 = 3
HIGH_D25 = 5
HIGH_D15 = 3
HIGH_D5 = 2
SEVERE_D25 = 6
SEVERE_D15 = 4
SEVERE_MA_D25 = 5  # 收盘 < MA50 时升级为 SEVERE 所需的 d25

# 闸门等级 → 新仓上限建议 %
POSITION_CAP = {"NORMAL": 100, "CAUTION": 60, "HIGH": 30, "SEVERE": 0}


def classify_risk(d5: int, d15: int, d25: int, market_below_ma: bool | None) -> str:
    """单指数风险分级。market_below_ma 为 None 时跳过 MA 升级规则。"""
    if d25 >= SEVERE_D25 or d15 >= SEVERE_D15:
        return "SEVERE"
    if market_below_ma is True and d25 >= SEVERE_MA_D25:
        return "SEVERE"
    if d25 >= HIGH_D25 or d15 >= HIGH_D15 or d5 >= HIGH_D5:
        return "HIGH"
    if d25 >= CAUTION_D25:
        return "CAUTION"
    return "NORMAL"


def combine_gate_level(results: list[IndexResult]) -> str:
    """三指数合成总闸门等级。

    规则：
    - 任一 SEVERE → SEVERE
    - 成长指数（创业板指/科创50）HIGH → HIGH
    - 主板 HIGH 且任一成长 ≥ CAUTION → HIGH（主板恶化向成长外溢）
    - 否则取三指数最高等级
    """
    if any(r.risk_level == "SEVERE" for r in results):
        return "SEVERE"

    def _role(r: IndexResult) -> str:
        return r.ftd_detail.get("role", "broad")

    growth = [r for r in results if _role(r) == "growth"]
    broad = next((r for r in results if _role(r) == "broad"), None)

    if any(r.risk_level == "HIGH" for r in growth):
        return "HIGH"
    if broad and broad.risk_level == "HIGH":
        return "HIGH"  # 主板 HIGH 本身即为 HIGH

    return max((r.risk_level for r in results), key=lambda lv: _RISK_ORDER[lv])


def position_cap(level: str) -> int:
    return POSITION_CAP[level]
