"""股指期货拥挤度（COT 替代）。

指标：持仓量 250 日分位（拥挤）、基差（期货/现货−1，方向）、QVIX 分位（情绪）。
信号优先级：EXTREME_FEAR > CROWDED_SHORT > CROWDED_LONG > NEUTRAL。
"""

from __future__ import annotations

import numpy as np


def percentile(values: np.ndarray, current: float) -> float:
    v = np.asarray(values, float)
    v = v[~np.isnan(v)]
    if len(v) == 0:
        return 50.0
    return round(float((v <= current).mean()) * 100, 1)


def basis_pct(futures_close: float, spot_close: float) -> float:
    if spot_close <= 0:
        return 0.0
    return (futures_close / spot_close - 1) * 100


def signal(oi_pct: float, basis_pct_value: float, qvix_pct: float) -> str:
    if qvix_pct >= 90 and basis_pct_value <= -1.0:
        return "EXTREME_FEAR"
    if oi_pct >= 80 and basis_pct_value <= -0.5:
        return "CROWDED_SHORT"
    if oi_pct >= 80 and basis_pct_value >= 0.3:
        return "CROWDED_LONG"
    return "NEUTRAL"


def crowding_score(oi_pct: float, qvix_pct: float, basis_pct_value: float) -> float:
    """0-100：持仓分位 50% + 波动分位 30% + 基差绝对值 20%。"""
    basis_component = min(abs(basis_pct_value) * 20, 100.0)
    score = 0.5 * oi_pct + 0.3 * qvix_pct + 0.2 * basis_component
    return round(min(max(score, 0.0), 100.0), 1)


def advice(sig: str) -> str:
    return {
        "EXTREME_FEAR": "极端恐慌拥挤：指数级逆向做多候选，等待现货企稳/FTD 确认。",
        "CROWDED_SHORT": "空头拥挤（深度贴水+高持仓）：反弹条件在积累，留意空头回补。",
        "CROWDED_LONG": "多头拥挤（升水+高持仓）：追多性价比低，警惕多杀多。",
        "NEUTRAL": "拥挤度中性：无指数级逆向信号，按闸门与主题执行。",
    }.get(sig, "")
