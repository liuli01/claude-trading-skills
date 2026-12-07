"""回测核心逻辑单元测试。

忠实性 golden test 用真实缓存数据：evaluate_stock 已产生的事件，逐个用独立
调用实盘函数重算 grade/score，验证完全一致。合成数据只测纯逻辑（收益/分位/粗筛）。
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
for _p in (
    REPO_ROOT / "scripts" / "ashare",
    REPO_ROOT / "scripts" / "ashare" / "backtest",
    REPO_ROOT / "skills" / "ashare-stockbee-signals" / "scripts",
    REPO_ROOT / "skills" / "ashare-vcp" / "scripts",
):
    sys.path.insert(0, str(_p))

import momentum_burst as mb  # noqa: E402
import screen_momentum as sm  # noqa: E402
import screen_vcp as svcp  # noqa: E402

import replay  # noqa: E402
import stats  # noqa: E402

BARS_DIR = REPO_ROOT / "data" / "ashare" / "backtest" / "hs300" / "bars"


def load_cached(code: str) -> pd.DataFrame:
    p = BARS_DIR / f"{code}.csv"
    if not p.exists():
        pytest.skip(f"真实缓存 {code} 不存在（需先 fetch）")
    df = pd.read_csv(p)
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").reset_index(drop=True)


def make_bars(n: int, start_price: float = 10.0, trend: float = 0.002) -> pd.DataFrame:
    """构造单调缓升的 bars（腾讯源字段：无 amount/turnover_rate）。

    trend=0.002：250 根累计涨幅约 65%，满足趋势模板"高于 52 周低 ≥30%"。
    """
    dates = pd.date_range("2023-01-01", periods=n, freq="D")
    prices = np.array([start_price * (1 + trend) ** i for i in range(n)])
    return pd.DataFrame(
        {
            "date": dates,
            "open": prices,
            "close": prices * 1.002,
            "high": prices * 1.01,
            "low": prices * 0.99,
            "volume_lots": np.full(n, 100000.0),
            "amount": np.full(n, np.nan),
            "turnover_rate": np.full(n, np.nan),
        }
    )


# ── 忠实性 golden test（真实缓存数据）──────────────────────────

@pytest.mark.parametrize("code", ["000001", "000063"])
def test_fidelity_cached(code: str):
    bars = load_cached(code)
    closes = bars["close"].to_numpy(dtype=float)
    events = replay.evaluate_stock(code, "测试", bars, {})
    assert events, f"{code} 应产生至少一个信号"

    for e in events:
        end = e["idx"]
        sl = bars.iloc[: end + 1]
        if e["source"] == "momentum":
            trend = sm.trend_template(sl)
            assert trend["pass"]
            contraction = sm.vcp_contraction(sl)
            pivot = sm.pivot_info(sl)
            ext = sm.extension_info(sl)
            assert sm.grade(trend, contraction, pivot, extended=ext["extended"]) == e["grade"]
        elif e["source"] == "stockbee":
            burst = mb.evaluate_burst(sl, mb.BurstParams())
            assert burst is not None
            assert burst["grade"] == e["grade"]
            assert burst["score"] == e["score"]
        elif e["source"] == "vcp":
            r = svcp.analyze_stock(
                code, "测试", closes[: end + 1], sl, None,
                prev_close=closes[end - 1], live_price=closes[end],
            )
            assert r["trend_ok"] and r["contraction_count"] >= 2 and r["shrinking"]
            assert r["grade"] == e["grade"]
            assert r["total"] == e["score"]


# ── 纯逻辑（合成数据）─────────────────────────────────────────

def test_trend_template_passes_on_rising():
    bars = make_bars(260)
    for end in (245, 250, 259):
        assert sm.trend_template(bars.iloc[: end + 1])["pass"]


def test_no_signal_before_warmup():
    bars = make_bars(260)
    events = replay.evaluate_stock("600000", "测试股", bars, {})
    assert all(e["idx"] >= replay.MIN_BARS for e in events), "预热期内不得产生信号"


def test_coarse_filter_price_bounds():
    bars = make_bars(260, start_price=400.0)  # 高价 > MAX_PRICE
    assert replay.evaluate_stock("600000", "测试股", bars, {}) == []


def test_st_excluded():
    bars = make_bars(260)
    assert replay.evaluate_stock("600000", "ST测试", bars, {}) == []


def test_forward_returns_indexing_and_cost():
    dates = pd.date_range("2024-01-01", periods=30, freq="D")
    opens = np.arange(100.0, 130.0)
    closes = opens + 0.5
    bars = pd.DataFrame(
        {
            "date": dates,
            "open": opens,
            "close": closes,
            "high": closes,
            "low": opens,
            "volume_lots": np.full(30, 100000.0),
        }
    )
    fr = stats.forward_returns_series(bars)
    expected_t1 = (101.5 / 101 - 1) * 100 - stats.FRICTION * 100
    assert fr.iloc[0]["fwd1"] == pytest.approx(expected_t1)
    expected_t5 = (105.5 / 101 - 1) * 100 - stats.FRICTION * 100
    assert fr.iloc[0]["fwd5"] == pytest.approx(expected_t5)
    assert np.isnan(fr.iloc[29]["fwd5"])


def test_forward_returns_close_entry():
    """信号日收盘入场：入场 close[idx]，出场 close[idx+h]。"""
    dates = pd.date_range("2024-01-01", periods=30, freq="D")
    opens = np.arange(100.0, 130.0)
    closes = opens + 0.5
    bars = pd.DataFrame(
        {
            "date": dates,
            "open": opens,
            "close": closes,
            "high": closes,
            "low": opens,
            "volume_lots": np.full(30, 100000.0),
        }
    )
    fr = stats.forward_returns_series(bars, entry="close")
    # 信号日 idx=0：入场 close[0]=100.5，出场 close[1]=101.5
    expected_t1 = (101.5 / 100.5 - 1) * 100 - stats.FRICTION * 100
    assert fr.iloc[0]["fwd1"] == pytest.approx(expected_t1)
    # T+5：入场 close[0]=100.5，出场 close[5]=105.5
    expected_t5 = (105.5 / 100.5 - 1) * 100 - stats.FRICTION * 100
    assert fr.iloc[0]["fwd5"] == pytest.approx(expected_t5)
    # 最后一根 idx=29 无法在信号日收盘后持有任何 horizon → 全 NaN
    assert np.isnan(fr.iloc[29]["fwd1"])
    # idx=28 有 fwd1（出场 close[29]）
    assert not np.isnan(fr.iloc[28]["fwd1"])


def test_t_test_sign():
    pos = stats.t_test([2.0] * 15 + [3.0] * 15)
    assert pos[0] is not None and pos[0] > 0
    neg = stats.t_test([-2.0] * 15 + [-3.0] * 15)
    assert neg[0] is not None and neg[0] < 0


def test_compute_rs_map_basic():
    dates = pd.date_range("2023-01-01", periods=130, freq="D")

    def series(mult):
        return pd.Series(np.linspace(10, 10 * (1 + mult), 130), index=dates)

    bars = {}
    for code, mult in (("A", 0.30), ("B", 0.10), ("C", 0.0)):
        close = series(mult).values
        bars[code] = pd.DataFrame(
            {
                "date": dates,
                "open": close,
                "close": close,
                "high": close,
                "low": close,
                "volume_lots": np.full(130, 1e5),
            }
        )
    bench = pd.Series(np.linspace(10, 11, 130), index=dates)  # 涨10%
    rs = replay.compute_rs_map(bars, bench)
    last = dates[-1]
    assert last in rs
    assert rs[last]["A"] > rs[last]["B"] > rs[last]["C"]
