"""配对交易数学：对冲比率、价差 z 分、半衰期、简化 ADF、配对筛选。

价差 = ln(A) − beta·ln(B)，beta 由 OLS 估计（A 对 B 回归）。
协整显著性用简化 ADF（滞后 0 期）的 rho t 统计量近似，
阈值参考 Engle-Granger 两变量 5% 临界值（约 −3.0 ~ −3.3）。
"""

from __future__ import annotations

import numpy as np

ADF_THRESHOLD = -3.0  # 简化 ADF：t 统计量越小越倾向平稳（拒绝单位根）
MIN_LEN = 60


def hedge_ratio(a: np.ndarray, b: np.ndarray) -> float:
    """ln(A) = alpha + beta·ln(B) 的 OLS beta。"""
    la, lb = np.log(np.asarray(a, float)), np.log(np.asarray(b, float))
    x = np.column_stack([np.ones_like(lb), lb])
    coef, *_ = np.linalg.lstsq(x, la, rcond=None)
    return float(coef[1])


def spread_series(a: np.ndarray, b: np.ndarray, beta: float) -> np.ndarray:
    return np.log(np.asarray(a, float)) - beta * np.log(np.asarray(b, float))


def spread_zscore(spread: np.ndarray) -> float | None:
    s = np.asarray(spread, float)
    if len(s) < 2:
        return None
    sd = float(np.std(s, ddof=1))
    if sd <= 1e-12:
        return None
    return float((s[-1] - np.mean(s)) / sd)


def half_life(spread: np.ndarray) -> float | None:
    """AR(1) 半衰期 = ln(2)/λ，λ = −rho。rho≥0（不回归）返回 None。"""
    s = np.asarray(spread, float)
    if len(s) < 10:
        return None
    x, y = s[:-1], s[1:]
    xm, ym = x.mean(), y.mean()
    denom = float(((x - xm) ** 2).sum())
    if denom <= 1e-12:
        return None
    rho = float(((x - xm) * (y - ym)).sum() / denom)
    if rho >= 1.0 or rho <= 0.0:
        return None
    return float(np.log(2) / -np.log(rho))


def adf_tstat(series: np.ndarray) -> float:
    """简化 ADF（滞后 0）：Δs_t = a + ρ·s_{t−1} + ε，返回 ρ 的 t 统计量。"""
    s = np.asarray(series, float)
    if len(s) < 10:
        return 0.0
    ds = np.diff(s)
    lag = s[:-1]
    x = np.column_stack([np.ones_like(lag), lag])
    coef, *_ = np.linalg.lstsq(x, ds, rcond=None)
    resid = ds - x @ coef
    dof = len(ds) - 2
    if dof <= 0:
        return 0.0
    sigma2 = float((resid**2).sum() / dof)
    cov = sigma2 * np.linalg.inv(x.T @ x)
    se = float(np.sqrt(max(cov[1, 1], 1e-30)))
    return float(coef[1] / se) if se > 0 else 0.0


def zscore_signal(z: float | None, entry_z: float = 2.0) -> str:
    if z is None:
        return "NEUTRAL"
    if z >= entry_z:
        return "SHORT_SPREAD"  # 价差过高 → 做空 A/做多 B
    if z <= -entry_z:
        return "LONG_SPREAD"  # 价差过低 → 做多 A/做空 B
    return "NEUTRAL"


def analyze_pair(a: np.ndarray, b: np.ndarray) -> dict:
    """单对分析：beta、价差序列、z 分、半衰期、ADF。"""
    beta = hedge_ratio(a, b)
    spread = spread_series(a, b, beta)
    return {
        "hedge_ratio": round(beta, 4),
        "spread_z": round(spread_zscore(spread), 3) if spread_zscore(spread) is not None else None,
        "half_life": round(half_life(spread), 1) if half_life(spread) else None,
        "adf_tstat": round(adf_tstat(spread), 2),
        "cointegrated": adf_tstat(spread) < ADF_THRESHOLD,
    }


def screen_pairs(
    price_map: dict[str, np.ndarray],
    min_corr: float = 0.7,
    min_half_life: float = 0.5,
    max_half_life: float = 60.0,
    min_len: int = MIN_LEN,
) -> list[dict]:
    """两两配对筛选：对数价格相关性 ≥ min_corr，协整通过，半衰期在区间内。"""
    codes = sorted(c for c, p in price_map.items() if len(p) >= min_len)
    pairs: list[dict] = []
    for i, a in enumerate(codes):
        la = np.log(np.asarray(price_map[a], float))
        for b in codes[i + 1 :]:
            lb = np.log(np.asarray(price_map[b], float))
            n = min(len(la), len(lb))
            xa, xb = la[-n:], lb[-n:]
            corr = float(np.corrcoef(xa, xb)[0, 1])
            if not np.isfinite(corr) or corr < min_corr:
                continue
            m = analyze_pair(np.exp(xa), np.exp(xb))
            if not m["cointegrated"]:
                continue
            hl = m["half_life"]
            if hl is None or not (min_half_life <= hl <= max_half_life):
                continue
            pairs.append({"a": a, "b": b, "corr": round(corr, 3), **m})
    pairs.sort(key=lambda p: abs(p["spread_z"] or 0), reverse=True)
    return pairs
