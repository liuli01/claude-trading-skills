"""gap_forecast 测试（TDD 先行）。

收盘后基于当日状态预测次日开盘缺口分布：
- 状态特征：震幅档(<1.5/1.5~3/≥3)、距30日低档(≤5/5~15/>15)、
  收盘位置档(≤0.3/0.3~0.7/≥0.7)、前3日涨跌、量能/30均档(<0.8/0.8~1.2/≥1.2)
- 分层查表：优先 (震幅,距30低) 组合；样本<30 退化为震幅档；再退化全样本基准
- 输出 7 档缺口概率（≤-1.5 / -1.5~-1 / -1~-0.5 / 平开±0.5 / 0.5~1 / 1~1.5 / ≥1.5）
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gap_forecast as gf


def _bars(n=400, seed=1):
    rng = np.random.default_rng(seed)
    c = 100 * np.cumprod(1 + rng.normal(0, 0.01, n))
    o = c * (1 + rng.normal(0, 0.004, n))
    h = np.maximum(o, c) * (1 + abs(rng.normal(0, 0.005, n)))
    l = np.minimum(o, c) * (1 - abs(rng.normal(0, 0.005, n)))
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=n, freq="D"),
            "open": o,
            "high": h,
            "low": l,
            "close": c,
            "amount": rng.uniform(1e8, 2e8, n),
        }
    )


def test_bucket_labels():
    assert gf.gap_bucket(-2.0) == "≤-1.5"
    assert gf.gap_bucket(-1.2) == "-1.5~-1"
    assert gf.gap_bucket(0.0) == "±0.5"
    assert gf.gap_bucket(0.9) == "0.5~1"
    assert gf.gap_bucket(2.0) == "≥1.5"


def test_state_key_components():
    bars = _bars()
    st = gf.state_of(bars)
    assert set(st) >= {"amp_bucket", "dist30_bucket", "cloc_bucket", "r3_sign", "vol30_bucket"}


def test_forecast_probs_sum_to_one_and_length():
    bars = _bars()
    out = gf.forecast(bars)
    assert len(out["probs"]) == 7
    assert abs(sum(out["probs"].values()) - 1.0) < 0.02
    assert 0 <= out["p_up_05"] <= 1
    assert 0 <= out["p_down_05"] <= 1


def test_forecast_reports_cell_and_sample():
    bars = _bars()
    out = gf.forecast(bars)
    assert "cell" in out and "n" in out and out["n"] > 0


def test_hierarchical_fallback_small_sample():
    # 极短历史：组合格样本不足 → 退化为基准，标记 fallback
    bars = _bars(n=40)
    out = gf.forecast(bars)
    assert out["fallback"] in ("base", "amp", "amp+dist")


def test_render_with_proxies():
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import gap_forecast as _gf

    bars = _bars()
    out = _gf.forecast(bars)
    md = _gf.render_markdown({"上证指数": out}, "20261215", {"a50_pct": -0.6, "yinn_pct": -4.0, "yang_pct": 4.1})
    assert "A50" in md and "YINN" in md
    assert "09:26" in md


def test_render_contains_table_and_date():
    bars = _bars()
    out = gf.forecast(bars)
    md = gf.render_markdown({"上证指数": out}, "20261214")
    assert "明日开盘缺口" in md
    assert "上证指数" in md
    assert "±0.5" in md