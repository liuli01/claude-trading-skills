"""突破计划数学测试（TDD red）。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import breakout_plan as bp


def test_plan_trade_lot_rounding():
    plan = bp.plan_trade(
        pivot=20.0, final_depth_pct=5.0, account=100000, risk_pct=1.0, max_position_pct=20.0
    )
    # stop = 20*(1-6%) = 18.8（深度 5%×1.2=6%），每股风险 1.2
    assert plan["stop"] == 18.8
    # 风险预算 1000 / 1.2 = 833 → 整手 800
    assert plan["shares"] == 800
    assert plan["shares"] % 100 == 0
    assert plan["risk_amount"] == 960.0
    assert plan["target_2r"] == 22.4
    assert plan["target_3r"] == 23.6


def test_plan_trade_position_cap():
    plan = bp.plan_trade(
        pivot=100.0, final_depth_pct=3.0, account=100000, risk_pct=1.0, max_position_pct=10.0
    )
    # 风险预算允许 1000/(100*0.036)=277 → 200 股；仓位上限 10% → 10000/100=100 股
    assert plan["shares"] == 100
    assert plan["capped_by"] == "max_position"


def test_stop_pct_clamped():
    assert bp.stop_pct(1.0) == 3.0  # 太紧的收缩给 3% 最小止损
    assert bp.stop_pct(8.0) == 9.6
    assert bp.stop_pct(20.0) == 10.0  # 上限 10%


def test_liquidity_note():
    plan = bp.plan_trade(
        pivot=20.0,
        final_depth_pct=5.0,
        account=100000,
        risk_pct=1.0,
        max_position_pct=20.0,
        turnover_wan=500.0,
    )
    assert plan["turnover_wan"] == 500.0
    assert "T+1" in " ".join(plan["notes"])


# ── 修复方向落地（回测验证 §8）：buy-stop 挂单 + 混合锚定止损 ──

def test_stop_for_fill_mixed_anchor():
    """混合锚定：stop = max(pivot×(1−sp), 成交价×0.93)。

    fill=21、pivot=20、深度5%→sp=6%：pivot 止损 18.8，7% 封顶 21×0.93=19.53
    → stop=19.53（跳空成交时封住风险，又尽量保住 pivot 技术位）。
    """
    stop, sp = bp.stop_for_fill(21.0, 5.0, pivot=20.0)
    assert sp == 6.0
    assert stop == 19.53


def test_stop_for_fill_near_pivot_keeps_technical_stop():
    """成交价贴近 pivot 时退化为 pivot 止损（保住技术位，不被正常回踩扫出）。"""
    stop, sp = bp.stop_for_fill(20.2, 5.0, pivot=20.0)
    # pivot 止损 18.8 > 20.2×0.93=18.786 → 取 18.8
    assert stop == 18.8


def test_stop_for_fill_without_pivot_falls_back_to_entry_anchor():
    """不传 pivot（兼容旧调用）→ 纯 entry 锚定。"""
    stop, sp = bp.stop_for_fill(21.0, 5.0)
    assert stop == 19.74


def test_plan_order_semantics():
    """计划显式表达 buy-stop 挂单语义：有效期 10 交易日、追高上限 5%。"""
    plan = bp.plan_trade(
        pivot=20.0, final_depth_pct=5.0, account=100000, risk_pct=1.0, max_position_pct=20.0
    )
    assert plan["order_type"] == "buy_stop"
    assert plan["valid_days"] == 10
    assert plan["chase_cap_pct"] == 5.0
    notes = " ".join(plan["notes"])
    assert "挂单价" in notes
    assert "成交价" in notes  # entry 锚定止损说明
    assert "追高" in notes


def test_plan_chase_cap_disabled():
    """chase_cap_pct=None 时不给追高上限说明。"""
    plan = bp.plan_trade(
        pivot=20.0, final_depth_pct=5.0, account=100000, risk_pct=1.0,
        max_position_pct=20.0, chase_cap_pct=None,
    )
    assert plan["chase_cap_pct"] is None
    assert "追高" not in " ".join(plan["notes"])


# ── 波动率聚集 → 风险预算缩放（图谱：高波动日 t=21~28，降仓保护）──


def test_volatility_scaler_low_vol_no_reduction():
    """低波动（振幅比≤1.0）→ 风险不缩放（×1.0）。"""
    assert bp.volatility_scaler(amp_ratio=0.8) == 1.0


def test_volatility_scaler_high_vol_reduces_risk():
    """高波动（振幅比≥2.0）→ 风险缩放到 0.5（降半仓）。"""
    assert bp.volatility_scaler(amp_ratio=2.5) == 0.5


def test_volatility_scaler_extreme_vol_floor():
    """极端高波动（振幅比≥3.0）→ 风险缩放到 0.3（下限，不全否决）。"""
    assert bp.volatility_scaler(amp_ratio=4.0) == 0.3


def test_volatility_scaler_mid_transition():
    """中过渡（振幅比 1.5~2.0）→ 线性插值 1.0→0.5。1.7 约 0.8。"""
    s = bp.volatility_scaler(amp_ratio=1.7)
    assert 0.7 <= s <= 0.9  # 1.7 在 1.5→2.0 的 40% 处，约 0.8


def test_volatility_scaler_none_passthrough():
    """amp_ratio=None（无数据）→ 不缩放（×1.0，不阻断）。"""
    assert bp.volatility_scaler(amp_ratio=None) == 1.0


def test_plan_trade_with_volatility_scale():
    """高波动日 risk_pct 应被缩放，shares 相应减少。"""
    plan_normal = bp.plan_trade(
        pivot=20.0, final_depth_pct=5.0, account=100000, risk_pct=1.0, max_position_pct=20.0
    )
    plan_highvol = bp.plan_trade(
        pivot=20.0, final_depth_pct=5.0, account=100000, risk_pct=1.0, max_position_pct=20.0,
        amp_ratio=3.0,
    )
    assert plan_highvol["shares"] < plan_normal["shares"]
    assert plan_highvol["vol_scale"] == 0.3
    assert "高波动" in " ".join(plan_highvol["notes"])
