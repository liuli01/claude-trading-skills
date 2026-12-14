"""close_forecast 测试（TDD 先行）。

开盘时（已知竞价缺口）+ 历史日线（截至昨日）预测当日收盘相对昨收的分布：
- 条件：缺口档 × 距30日低档 × 前日量能档（分层查表，样本<30退化）
- 输出：7 档日涨跌概率 + P(涨≥0.5/1/1.5/2%) / P(跌≥0.5/1/1.5/2%)
- 午盘支持：--mid-ret（现价vs开盘%）与 --mid-vol（当前量/昨全天），
  输出「进度评估」：历史 close-vs-open 分布中位、当前所处位置、修复/回吐需求
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import close_forecast as cf


def _bars(n=500, seed=2):
    rng = np.random.default_rng(seed)
    c = 100 * np.cumprod(1 + rng.normal(0, 0.012, n))
    o = c * (1 + rng.normal(0, 0.005, n))
    h = np.maximum(o, c) * (1 + abs(rng.normal(0, 0.006, n)))
    l = np.minimum(o, c) * (1 - abs(rng.normal(0, 0.006, n)))
    return pd.DataFrame(
        {
            "date": pd.date_range("2023-01-01", periods=n, freq="D"),
            "open": o,
            "high": h,
            "low": l,
            "close": c,
            "amount": rng.uniform(1e8, 2e8, n),
        }
    )


def test_gap_bucket_label():
    assert cf.gap_bucket(0.0) == "±0.5"
    assert cf.gap_bucket(-1.2) == "-1.5~-1"
    assert cf.gap_bucket(1.2) == "1~1.5"


def test_forecast_probs_sum():
    bars = _bars()
    out = cf.forecast(bars, gap=0.6)
    assert len(out["probs"]) == 9
    assert abs(sum(out["probs"].values()) - 1.0) < 0.03


def test_forecast_up_down_thresholds():
    bars = _bars()
    out = cf.forecast(bars, gap=0.6)
    for k in ("p_up_05", "p_up_1", "p_up_15", "p_up_2", "p_down_05", "p_down_1", "p_down_15", "p_down_2"):
        assert 0.0 <= out[k] <= 1.0, k
    assert out["p_up_1"] <= out["p_up_05"] + 1e-9
    assert out["p_up_2"] <= out["p_up_15"] + 1e-9


def test_forecast_cell_and_fallback():
    bars = _bars()
    out = cf.forecast(bars, gap=0.6)
    assert out["n"] > 0
    assert out["fallback"] in ("none", "gap", "base")


def test_midday_progress_computed():
    bars = _bars()
    prog = cf.midday_progress(bars, gap=0.6, mid_ret=-0.8, mid_vol=0.9)
    assert "hist_median_open" in prog
    assert "need_repair" in prog
    assert prog["mid_ret"] == -0.8


def test_render_includes_midday_section():
    bars = _bars()
    out = cf.forecast(bars, gap=0.6)
    out["midday"] = cf.midday_progress(bars, gap=0.6, mid_ret=-0.8, mid_vol=0.9)
    md = cf.render_markdown({"上证指数": out}, "20261214")
    assert "当日收盘" in md
    assert "午盘进度" in md
    assert "上证指数" in md