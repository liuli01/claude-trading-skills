"""市场顶部风险合成：闸门 + 宽度 + 轮动 + 派发日。

移植自美股 market-top-detector 的"多成分合成"思路，成分替换为本地已验证数据：
- 闸门 level（派发日 + FTD 的结果）
- 宽度分（MA 上方占比等）
- 风格轮动状态（进攻 vs 防御）
- 各指数有效派发日数（d25 最大者）

评分 0-100：LOW <25 / MEDIUM 25-49 / HIGH 50-74 / EXTREME ≥75。
"""

from __future__ import annotations

GATE_POINTS = {"NORMAL": 0, "CAUTION": 20, "HIGH": 40, "SEVERE": 55}


def gate_component(level: str | None) -> int:
    return GATE_POINTS.get(level or "", 0)


def breadth_component(score: float | None) -> float:
    """宽度越弱风险越高：(70 − 宽度分) × 0.5，上限 35。"""
    if score is None:
        return 10.0
    return round(min(max(0.0, 70.0 - score) * 0.5, 35.0), 1)


def rotation_component(regime: str | None) -> int:
    if regime == "RISK_ON":
        return 0
    if regime == "RISK_OFF":
        return 15
    return 5


def distribution_component(max_d25: int | None) -> int:
    n = max_d25 or 0
    if n >= 5:
        return 20
    if n >= 3:
        return 12
    if n >= 1:
        return 5
    return 0


def classify(score: float) -> str:
    if score >= 75:
        return "EXTREME"
    if score >= 50:
        return "HIGH"
    if score >= 25:
        return "MEDIUM"
    return "LOW"


def advice(level: str) -> str:
    return {
        "LOW": "顶部风险低：按闸门与信号正常执行。",
        "MEDIUM": "顶部风险中等：新仓减半，优先强势主题与高股息防守。",
        "HIGH": "顶部风险高：只做最强信号，仓位不超过 30%，收紧止损。",
        "EXTREME": "顶部风险极高：不新开仓，逐步兑现浮盈，保留现金。",
    }.get(level, "")


def composite_top_risk(
    gate_level: str | None, breadth_score: float | None, rotation: str | None, max_d25: int | None
) -> dict:
    components = {
        "gate": gate_component(gate_level),
        "breadth": breadth_component(breadth_score),
        "rotation": rotation_component(rotation),
        "distribution": distribution_component(max_d25),
    }
    score = round(min(sum(components.values()), 100.0), 1)
    level = classify(score)
    return {"score": score, "level": level, "components": components, "advice": advice(level)}
