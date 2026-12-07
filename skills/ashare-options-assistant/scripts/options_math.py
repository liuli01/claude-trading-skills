"""ETF 期权助手数学：合约解析、ATM 跨式、QVIX regime。

ATM 判定不依赖标的现货价，而用 put-call parity：
同一行权价下 |call − put| 最小者视为最接近平值；
隐含远期 = strike + call − put（零利率近似）。
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

_CODE_STRIKE = re.compile(r"(\d{5})$")


def percentile(values: np.ndarray, current: float) -> float:
    v = np.asarray(values, float)
    v = v[~np.isnan(v)]
    if len(v) == 0:
        return 50.0
    return round(float((v <= current).mean()) * 100, 1)


def qvix_regime(pct: float) -> str:
    if pct < 25:
        return "LOW"
    if pct < 75:
        return "NORMAL"
    if pct < 90:
        return "HIGH"
    return "EXTREME"


def parse_chain(df: pd.DataFrame) -> pd.DataFrame:
    """解析期权链 → [code, kind, strike, price]。无法识别 call/put 的行丢弃。"""
    if df is None or df.empty or "合约交易代码" not in df.columns:
        return pd.DataFrame(columns=["code", "kind", "strike", "price"])
    out = []
    for _, r in df.iterrows():
        code = str(r.get("合约交易代码", ""))
        if "C" in code:
            kind = "call"
        elif "P" in code:
            kind = "put"
        else:
            continue
        m = _CODE_STRIKE.search(code)
        if m:
            strike = int(m.group(1)) / 1000.0
        else:
            strike = pd.to_numeric(r.get("行权价"), errors="coerce")
        price = pd.to_numeric(r.get("当前价"), errors="coerce")
        if pd.isna(strike) or pd.isna(price):
            continue
        out.append({"code": code, "kind": kind, "strike": float(strike), "price": float(price)})
    return pd.DataFrame(out, columns=["code", "kind", "strike", "price"])


def atm_straddle(chain: pd.DataFrame) -> dict | None:
    """按 put-call parity 找 ATM 行权价并计算跨式成本与盈亏平衡。"""
    if chain is None or chain.empty:
        return None
    # 同一行权价可能有多个月份系列（A/M 等字母），按最后一条聚合
    calls = chain[chain["kind"] == "call"].groupby("strike")["price"].last()
    puts = chain[chain["kind"] == "put"].groupby("strike")["price"].last()
    common = calls.index.intersection(puts.index)
    if len(common) == 0:
        return None
    diffs = (calls.loc[common] - puts.loc[common]).abs()
    strike = float(diffs.idxmin())
    call = float(calls.loc[strike])
    put = float(puts.loc[strike])
    cost = round(call + put, 4)
    return {
        "strike": strike,
        "call_price": call,
        "put_price": put,
        "straddle_cost": cost,
        "breakeven_up": round(strike + cost, 4),
        "breakeven_down": round(strike - cost, 4),
        "max_loss": cost,
        "implied_forward": round(strike + call - put, 4),
    }
