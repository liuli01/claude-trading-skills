"""Kanchi 红利 SOP 五步评分（A 股适配）。

步骤：
1. 收益门槛：股息率 ≥ floor（默认 3%）
2. 可持续性：连续分红 ≥3 年且最近一年不砍息
3. 质量：ROE ≥10%、EPS >0、每股经营现金流 >0
4. 估值：PER×PBR ≤ 22.5 且派息率 ≤0.8
5. 回调买点：现价 ≤ 买入价（历史平均股息率 + alpha 反推）

档位：s1–s3 任一失败 → REJECT；s4 失败 → REVIEW；s5 失败 → WAIT_ENTRY；全过 → PASS。
"""

from __future__ import annotations

import pandas as pd

MAX_PER_X_PBR = 22.5
MAX_PAYOUT = 0.8
MIN_STREAK = 3
MIN_ROE = 10.0


def step_yield(yield_pct: float | None, floor: float = 3.0) -> dict:
    ok = yield_pct is not None and yield_pct >= floor
    return {"pass": ok, "value": yield_pct, "rule": f"股息率 ≥ {floor}%"}


def step_sustainability(streak: int | None, dps_growth_ok: bool) -> dict:
    ok = (streak or 0) >= MIN_STREAK and dps_growth_ok
    return {
        "pass": ok,
        "value": {"streak": streak, "no_cut": dps_growth_ok},
        "rule": f"连续分红 ≥{MIN_STREAK} 年且不砍息",
    }


def step_quality(roe: float | None, eps: float | None, ocfps: float | None) -> dict:
    ok = (
        roe is not None
        and roe >= MIN_ROE
        and eps is not None
        and eps > 0
        and ocfps is not None
        and ocfps > 0
    )
    return {
        "pass": ok,
        "value": {"roe": roe, "eps": eps, "ocfps": ocfps},
        "rule": f"ROE≥{MIN_ROE}%、EPS>0、每股经营现金流>0",
    }


def step_valuation(
    pe: float | None,
    pb: float | None,
    payout: float | None,
    max_per_x_pbr: float = MAX_PER_X_PBR,
    max_payout: float = MAX_PAYOUT,
) -> dict:
    per_x_pbr = pe * pb if pe and pb and pe > 0 and pb > 0 else None
    ok = (
        per_x_pbr is not None
        and per_x_pbr <= max_per_x_pbr
        and payout is not None
        and payout <= max_payout
    )
    return {
        "pass": ok,
        "value": {"pe": pe, "pb": pb, "per_x_pbr": per_x_pbr, "payout": payout},
        "rule": f"PER×PBR ≤{max_per_x_pbr} 且派息率 ≤{max_payout}",
    }


def step_entry(price: float | None, buy_price: float | None) -> dict:
    ok = price is not None and buy_price is not None and price <= buy_price
    return {
        "pass": ok,
        "value": {"price": price, "buy_price": buy_price},
        "rule": "现价 ≤ 买入价（历史平均股息率 + alpha）",
    }


def buy_price(dps: float, avg_yield_pct: float, alpha_pp: float) -> float | None:
    target = avg_yield_pct + alpha_pp
    if dps <= 0 or target <= 0:
        return None
    return round(dps / (target / 100), 2)


def avg_historical_yield(bars: pd.DataFrame, yearly: dict[int, float]) -> float | None:
    """按年：DPS / 当年均价 → 各年股息率均值（%）。bars 需含 date/close。"""
    if bars is None or bars.empty or not yearly:
        return None
    df = bars.copy()
    df["date"] = pd.to_datetime(df["date"])
    df["_year"] = df["date"].dt.year
    means = df.groupby("_year")["close"].mean()
    yields = []
    for year, dps in yearly.items():
        if year in means.index and means[year] > 0 and dps > 0:
            yields.append(dps / float(means[year]) * 100)
    return round(sum(yields) / len(yields), 2) if yields else None


def payout_ratio(dps: float | None, eps: float | None) -> float | None:
    if not dps or eps is None or eps <= 0:
        return None
    return round(dps / eps, 3)


def tier(steps: dict[str, dict]) -> str:
    if not all(steps.get(k, {}).get("pass") for k in ("s1", "s2", "s3")):
        return "REJECT"
    if not steps.get("s4", {}).get("pass"):
        return "REVIEW"
    if not steps.get("s5", {}).get("pass"):
        return "WAIT_ENTRY"
    return "PASS"
