"""配对交易数学函数测试（TDD red）。"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pair_math as pm


def test_hedge_ratio_recovers_slope():
    # 对数域回归：A = B^2 → ln(A) = 2·ln(B) → beta≈2
    rng = np.random.default_rng(42)
    b = np.linspace(10, 12, 200) + rng.normal(0, 0.01, 200)
    a = b**2
    beta = pm.hedge_ratio(a, b)
    assert abs(beta - 2.0) < 0.02


def test_spread_zscore_positive_when_last_spike():
    spread = np.array([0.0, 0.1, -0.1, 0.0, 0.05, 2.0])
    z = pm.spread_zscore(spread)
    assert z > 2.0


def test_spread_zscore_zero_variance():
    assert pm.spread_zscore(np.array([1.0, 1.0, 1.0])) is None


def test_half_life_mean_reverting():
    # AR(1): s_t = 0.8 s_{t-1} + eps → half-life = ln(2)/-ln(0.8) ≈ 3.1
    rng = np.random.default_rng(0)
    s = [0.0]
    for _ in range(500):
        s.append(0.8 * s[-1] + rng.normal(0, 0.1))
    hl = pm.half_life(np.array(s))
    assert 2.5 < hl < 4.0


def test_half_life_random_walk_none():
    rng = np.random.default_rng(1)
    s = np.cumsum(rng.normal(0, 0.1, 500))
    hl = pm.half_life(s)
    assert hl is None or hl > 60


def test_adf_tstat_stationary_vs_random_walk():
    rng = np.random.default_rng(2)
    s = [0.0]
    for _ in range(400):
        s.append(0.5 * s[-1] + rng.normal(0, 0.1))
    stationary_t = pm.adf_tstat(np.array(s))
    rw = np.cumsum(rng.normal(0, 0.1, 401))
    rw_t = pm.adf_tstat(rw)
    assert stationary_t < -3.0
    assert rw_t > pm.ADF_THRESHOLD  # 随机游走不应通过协整检验


def test_find_pairs_filters_and_ranks():
    rng = np.random.default_rng(3)
    base = np.cumsum(rng.normal(0, 0.01, 300)) + 5
    dev = [0.0]
    for _ in range(299):
        dev.append(0.7 * dev[-1] + rng.normal(0, 0.01))
    price_map = {
        "A": np.exp(base),
        "B": np.exp(0.95 * base + np.array(dev)),  # 与 A 协整（AR(1) 价差）
        "C": np.exp(np.cumsum(rng.normal(0, 0.01, 300))),  # 独立随机游走
    }
    pairs = pm.screen_pairs(price_map, min_corr=0.7, min_half_life=0.5, max_half_life=60)
    codes = {tuple(sorted((p["a"], p["b"]))) for p in pairs}
    assert ("A", "B") in codes
    assert ("A", "C") not in codes
    ab = next(p for p in pairs if tuple(sorted((p["a"], p["b"]))) == ("A", "B"))
    assert ab["corr"] > 0.9
    assert ab["half_life"] is not None


def test_signal_from_zscore():
    assert pm.zscore_signal(2.5, entry_z=2.0) == "SHORT_SPREAD"
    assert pm.zscore_signal(-2.5, entry_z=2.0) == "LONG_SPREAD"
    assert pm.zscore_signal(0.5, entry_z=2.0) == "NEUTRAL"
