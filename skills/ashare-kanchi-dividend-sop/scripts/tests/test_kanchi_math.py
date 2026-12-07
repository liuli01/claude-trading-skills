"""Kanchi 红利 SOP 评分测试（TDD red）。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kanchi_math as km


def _base():
    return dict(
        yield_pct=4.0,
        streak=5,
        dps_growth_ok=True,
        roe=15.0,
        eps=1.2,
        ocfps=1.5,
        pe=10.0,
        pb=1.2,
        payout=0.6,
        price=20.0,
        buy_price=22.0,
    )


def test_step1_yield():
    assert km.step_yield(4.0, floor=3.0)["pass"] is True
    assert km.step_yield(2.9, floor=3.0)["pass"] is False


def test_step2_sustainability():
    assert km.step_sustainability(streak=5, dps_growth_ok=True)["pass"] is True
    assert km.step_sustainability(streak=2, dps_growth_ok=True)["pass"] is False
    assert km.step_sustainability(streak=5, dps_growth_ok=False)["pass"] is False


def test_step3_quality():
    assert km.step_quality(roe=15, eps=1.2, ocfps=1.5)["pass"] is True
    assert km.step_quality(roe=8, eps=1.2, ocfps=1.5)["pass"] is False
    assert km.step_quality(roe=15, eps=-0.1, ocfps=1.5)["pass"] is False
    assert km.step_quality(roe=15, eps=1.2, ocfps=-0.1)["pass"] is False


def test_step4_valuation():
    assert km.step_valuation(pe=10, pb=1.2, payout=0.6)["pass"] is True
    assert km.step_valuation(pe=20, pb=2.0, payout=0.6)["pass"] is False  # PER×PBR=40
    assert km.step_valuation(pe=10, pb=1.2, payout=0.95)["pass"] is False  # 派息率过高


def test_step5_entry():
    assert km.step_entry(price=20.0, buy_price=22.0)["pass"] is True
    assert km.step_entry(price=24.0, buy_price=22.0)["pass"] is False


def test_buy_price_from_avg_yield():
    # 最新 DPS 1.0；历史平均股息率 3.0% + alpha 0.5pp → 买点 = 1.0 / 3.5% ≈ 28.57
    assert abs(km.buy_price(dps=1.0, avg_yield_pct=3.0, alpha_pp=0.5) - 28.57) < 0.01


def test_tier_branches():
    steps = {k: {"pass": True} for k in ("s1", "s2", "s3", "s4", "s5")}
    assert km.tier(steps) == "PASS"
    steps["s5"]["pass"] = False
    assert km.tier(steps) == "WAIT_ENTRY"
    steps["s4"]["pass"] = False
    assert km.tier(steps) == "REVIEW"
    steps["s3"]["pass"] = False
    assert km.tier(steps) == "REJECT"


def test_avg_historical_yield():
    # 2024 年均价 20、DPS 0.8 → 4%；2025 年均价 25、DPS 1.0 → 4%；平均 4%
    import pandas as pd

    bars = pd.DataFrame(
        {
            "date": pd.to_datetime(["2024-06-03", "2024-12-02", "2025-06-03", "2025-12-01"]),
            "close": [20.0, 20.0, 25.0, 25.0],
        }
    )
    assert abs(km.avg_historical_yield(bars, {2024: 0.8, 2025: 1.0}) - 4.0) < 1e-6


def test_payout_ratio():
    assert km.payout_ratio(0.6, 1.2) == 0.5
    assert km.payout_ratio(0.6, 0.0) is None
