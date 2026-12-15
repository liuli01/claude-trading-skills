"""突破计划纯计算：止损、整手、风险预算、仓位上限、T+1 提示。

移植自美股 breakout-trade-planner，按 A 股规则调整：
- 100 股整手
- T+1：买入当日不可卖出
- 止损宽度按 VCP 末次收缩深度 ×1.2，夹在 3%–10%

2026-12-07 回测验证后调整（见 docs/superpowers/specs/
2026-12-04-ashare-signal-backtest-conclusion.md §8/§9）：
- 入场语义改为 buy-stop 挂单价 = pivot（有效期 10 个交易日，未上穿不入场，
  一字涨停日不成交），而非盲买次日开盘——基线次日开盘入场平均 R -0.183，
  挂单确认入场 +0.222（t=3.05）
- 止损混合锚定：stop = max(pivot×(1−stop_pct), 成交价×(1−7%))——pivot 技术位为底、
  跳空成交时真实风险封顶 7%。回测 8 变体中最优（ABM：全样本 +0.293R t=3.12，
  RISK_ON +0.573R t=2.98，资金曲线 +99%）
- 追高上限：开盘超买点 5% 放弃（A2 变体 +0.301R，且 T+20 僵尸单从 131 降到 17）
"""

from __future__ import annotations

LOT = 100
ORDER_VALID_DAYS = 10
DEFAULT_CHASE_CAP_PCT = 5.0
MAX_FILL_RISK_PCT = 7.0  # 混合锚定：跳空成交时真实风险封顶 7%（回测验证 ABM 最优）

# 波动率聚集 → 风险缩放（图谱验证：高波动日 t=21~28，后5日仍是高波动）
# 振幅比 = 当日振幅 / 前5日振幅均值；≥2.0 为高波动，≥3.0 为极端
VOL_SCALE_HIGH = 2.0   # 高波动阈值
VOL_SCALE_EXTREME = 3.0  # 极端高波动阈值
VOL_SCALE_HIGH_FACTOR = 0.5   # 高波动 → 风险预算 ×0.5
VOL_SCALE_EXTREME_FACTOR = 0.3  # 极端 → ×0.3（下限，不全否决）


def volatility_scaler(amp_ratio: float | None) -> float:
    """按波动率聚集效应缩放风险预算（高波动日降仓）。

    amp_ratio = 当日振幅 / 前5日振幅均值（None=无数据→不缩放）。
    返回 risk_pct 的缩放因子：≤1.5→×1.0，1.5~2.0 线性→0.5，
    2.0~3.0 线性→0.5~0.3，≥3.0→×0.3（下限，不全否决）。
    """
    if amp_ratio is None or amp_ratio <= 1.5:
        return 1.0
    if amp_ratio >= VOL_SCALE_EXTREME:
        return VOL_SCALE_EXTREME_FACTOR
    if amp_ratio >= VOL_SCALE_HIGH:
        return VOL_SCALE_HIGH_FACTOR
    # 1.5~2.0 线性插值 1.0→0.5
    return round(1.0 - (amp_ratio - 1.5) * (1.0 - VOL_SCALE_HIGH_FACTOR) / 0.5, 2)


def stop_pct(depth_pct: float) -> float:
    return round(min(max(depth_pct * 1.2, 3.0), 10.0), 2)


def stop_for_fill(
    fill_price: float, depth_pct: float | None, pivot: float | None = None
) -> tuple[float, float]:
    """成交后计算混合锚定止损：stop = max(pivot×(1−stop_pct), 成交价×(1−7%))。

    pivot 技术位为底（成交价贴近 pivot 时止损在 pivot 下方，不被正常回踩扫出），
    跳空成交时真实风险封顶 7%（避免 pivot 锚定把风险放大到标称约 2 倍）。
    不传 pivot 时退化为纯 entry 锚定（兼容旧调用）。
    返回 (stop, stop_pct)。
    """
    sp = stop_pct(depth_pct if depth_pct else 5.0)
    cap_stop = fill_price * (1 - MAX_FILL_RISK_PCT / 100)
    if pivot is None:
        return round(fill_price * (1 - sp / 100), 2), sp
    return round(max(pivot * (1 - sp / 100), cap_stop), 2), sp


def plan_trade(
    pivot: float,
    final_depth_pct: float | None,
    account: float,
    risk_pct: float,
    max_position_pct: float,
    turnover_wan: float | None = None,
    chase_cap_pct: float | None = DEFAULT_CHASE_CAP_PCT,
    amp_ratio: float | None = None,
    industry_factor: float = 1.0,
) -> dict:
    sp = stop_pct(final_depth_pct if final_depth_pct else 5.0)
    # 波动率聚集缩放：高波动日降低风险预算（图谱：t=21~28）
    vol_scale = volatility_scaler(amp_ratio)
    scaled_risk_pct = risk_pct * vol_scale * industry_factor
    # 参考止损：假设按 pivot 成交（此时 entry 锚定 = pivot 锚定，数值相同）
    stop = round(pivot * (1 - sp / 100), 2)
    risk_per_share = round(pivot - stop, 2)
    budget = account * scaled_risk_pct / 100
    shares = int((budget / risk_per_share) // LOT) * LOT if risk_per_share > 0 else 0
    capped_by = "risk_budget"
    max_shares = int((account * max_position_pct / 100 / pivot) // LOT) * LOT
    if max_shares < shares:
        shares = max(0, max_shares)
        capped_by = "max_position"
    notes = [
        "A股 T+1：买入当日不可卖出，止损最早次日生效",
        "按 100 股整手成交",
        f"buy-stop 挂单价 {pivot}，有效期 {ORDER_VALID_DAYS} 个交易日；"
        "未上穿不入场，一字涨停日不成交",
        f"止损混合锚定：成交后 stop = max(买点×(1−{sp}%), 成交价×(1−{MAX_FILL_RISK_PCT}%))"
        "（跳空成交时用 stop_for_fill(成交价, depth, pivot) 重算，勿用本表参考值）",
    ]
    if chase_cap_pct is not None:
        notes.append(f"开盘超买点 {chase_cap_pct}% 放弃本次交易（追高上限）")
    if turnover_wan is not None and turnover_wan < 500:
        notes.append("成交额偏低（<500 万），注意冲击成本")
    if vol_scale < 1.0:
        notes.append(
            f"⚠️ 高波动日（振幅比 {amp_ratio}），风险预算缩放 ×{vol_scale}"
            f"（{risk_pct}%→{scaled_risk_pct}%，波动率聚集保护）"
        )
    return {
        "entry": pivot,
        "order_type": "buy_stop",
        "valid_days": ORDER_VALID_DAYS,
        "chase_cap_pct": chase_cap_pct,
        "stop": stop,
        "stop_pct": sp,
        "risk_per_share": risk_per_share,
        "shares": shares,
        "position_value": round(shares * pivot, 2),
        "risk_amount": round(shares * risk_per_share, 2),
        "target_2r": round(pivot + 2 * risk_per_share, 2),
        "target_3r": round(pivot + 3 * risk_per_share, 2),
        "capped_by": capped_by,
        "turnover_wan": turnover_wan,
        "vol_scale": vol_scale,
        "scaled_risk_pct": round(scaled_risk_pct, 3),
        "notes": notes,
    }
