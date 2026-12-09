"""volume_regime_matrix 量价位置矩阵观察哨测试（TDD 先行）。

矩阵规则（上证 36 年数据验证）：
- 价格位置（相对 120 日高/低点）：
  - HIGH_DROP：距高点 <-5%（高位下跌区，派发风险）
  - MID：中位区（距高点≥-5% 且距低点>5%）—— 黄金买点区
  - LOW_BOUNCE：距低点 ≤5%（低位反弹区）
- 量能档位（120 日量比分位）：
  - LOW：量比 <20% 分位（缩量）
  - HIGH：量比 >80% 分位（放量）
  - MID：其余
- 买点判定（数据验证过的正期望组合）：
  - MID 区 + 任意量能 → BUY（中位区黄金买点，+5.6~6.2%/77%）
  - LOW_BOUNCE + HIGH 量 → BUY（低位放量出清，+6.31%/61%/t=2.76）
  - LOW_BOUNCE + LOW 量 → AVOID（阴跌中继，+0.52%/42%）
  - HIGH_DROP + LOW 量 → AVOID（派发中继，+0.52%/45%）
  - 其余 → WATCH
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import volume_regime_matrix as vrm


def _bars(closes, amounts):
    n = len(closes)
    return pd.DataFrame(
        {
            "date": pd.date_range("2026-01-01", periods=n, freq="D"),
            "open": closes,
            "close": closes,
            "high": [c * 1.01 for c in closes],
            "low": [c * 0.99 for c in closes],
            "amount": amounts,
        }
    )


# 短窗口（win=30）便于测试构造；实盘用 120。历史量能需有方差才能算分位。
# 需要 >W+1 根数据：前 W 根建立均量，之后至少 20 根历史量比算分位，最后一根评估。
W = 30
HIST_LEN = W + 30  # 60 根历史，其中 30 根可算量比分位
HIST_AMOUNTS = [500 + (i % 4) * 500 for i in range(HIST_LEN)]  # 500/1000/1500/2000 循环


def _build(closes, amounts):
    return _bars(closes, amounts)


# ── 价格位置判定 ─────────────────────────────────────────


def test_price_region_mid():
    # 前 W 日 90→105 缓升；末日 105 → 距高点 -4.5%（MID），距低点 +16.7%（MID）
    closes = [90 + i * (15.0 / HIST_LEN) for i in range(HIST_LEN)] + [105.0]
    df = _build(closes, [1000.0] * (HIST_LEN + 1))
    region = vrm.price_region(df, win=W)
    assert region == "MID"


def test_price_region_high_drop():
    # 最近 W 日内高点 110、低点 90；末日 100 → 距高点 -9.1%（<-5%），距低点 +11%（>5%）→ HIGH_DROP
    closes = [100.0] * HIST_LEN + [100.0]
    closes[HIST_LEN - 15] = 110.0  # 落在 win 窗口内
    closes[HIST_LEN - 10] = 90.0
    df = _build(closes, [1000.0] * (HIST_LEN + 1))
    region = vrm.price_region(df, win=W)
    assert region == "HIGH_DROP"


def test_price_region_low_bounce():
    # 最近 W 日内低点 90；末日 92 → 距低点 +2.2%（≤5% → LOW_BOUNCE）
    closes = [100.0] * HIST_LEN + [92.0]
    closes[HIST_LEN - 10] = 90.0
    df = _build(closes, [1000.0] * (HIST_LEN + 1))
    region = vrm.price_region(df, win=W)
    assert region == "LOW_BOUNCE"


# ── 量能档位判定 ─────────────────────────────────────────


def test_volume_tier_high():
    # 前 W 日量能波动 500~2000；末日量 5000 → 量比高 → HIGH
    closes = [100.0] * (HIST_LEN + 1)
    amounts = HIST_AMOUNTS[:HIST_LEN] + [5000.0]
    df = _build(closes, amounts)
    tier = vrm.volume_tier(df, win=W)
    assert tier == "HIGH"


def test_volume_tier_low():
    # 前 W 日量能波动 500~2000；末日量 100 → 量比极低 → LOW
    closes = [100.0] * (HIST_LEN + 1)
    amounts = HIST_AMOUNTS[:HIST_LEN] + [100.0]
    df = _build(closes, amounts)
    tier = vrm.volume_tier(df, win=W)
    assert tier == "LOW"


def test_volume_tier_mid():
    closes = [100.0] * (HIST_LEN + 1)
    amounts = HIST_AMOUNTS[:HIST_LEN] + [1000.0]
    df = _build(closes, amounts)
    tier = vrm.volume_tier(df, win=W)
    assert tier == "MID"


# ── 矩阵买点判定 ─────────────────────────────────────────


def test_signal_mid_any_volume_is_buy():
    closes = [90 + i * (15.0 / HIST_LEN) for i in range(HIST_LEN)] + [105.0]
    for amt in [100.0, 1000.0, 5000.0]:
        df = _build(closes, HIST_AMOUNTS[:HIST_LEN] + [amt])
        st = vrm.evaluate(df, win=W)
        assert st["action"] == "BUY", f"MID + {amt} 应为 BUY"


def test_signal_low_bounce_high_volume_is_buy():
    closes = [100.0] * HIST_LEN + [92.0]
    closes[HIST_LEN - 10] = 90.0
    amounts = HIST_AMOUNTS[:HIST_LEN] + [5000.0]
    df = _build(closes, amounts)
    st = vrm.evaluate(df, win=W)
    assert st["action"] == "BUY"


def test_signal_low_bounce_low_volume_is_avoid():
    closes = [100.0] * HIST_LEN + [92.0]
    closes[HIST_LEN - 10] = 90.0
    amounts = HIST_AMOUNTS[:HIST_LEN] + [100.0]
    df = _build(closes, amounts)
    st = vrm.evaluate(df, win=W)
    assert st["action"] == "AVOID"


def test_signal_high_drop_low_volume_is_avoid():
    closes = [100.0] * HIST_LEN + [100.0]
    closes[HIST_LEN - 15] = 110.0
    closes[HIST_LEN - 5] = 90.0
    amounts = HIST_AMOUNTS[:HIST_LEN] + [100.0]
    df = _build(closes, amounts)
    st = vrm.evaluate(df, win=W)
    assert st["action"] == "AVOID"


def test_signal_high_drop_high_volume_is_watch():
    closes = [100.0] * HIST_LEN + [100.0]
    closes[HIST_LEN - 15] = 110.0
    closes[HIST_LEN - 5] = 90.0
    amounts = HIST_AMOUNTS[:HIST_LEN] + [5000.0]
    df = _build(closes, amounts)
    st = vrm.evaluate(df, win=W)
    assert st["action"] == "WATCH"


def test_volume_column_alias():
    # 链路 index_bars/ 列名是 volume → 应兼容
    closes = [90 + i * (15.0 / HIST_LEN) for i in range(HIST_LEN)] + [105.0]
    df = _build(closes, [1000.0] * (HIST_LEN + 1)).rename(columns={"amount": "volume"})
    st = vrm.evaluate(df, win=W)
    assert st["price_region"] == "MID"


def test_reported_fields():
    closes = [90 + i * (15.0 / HIST_LEN) for i in range(HIST_LEN)] + [105.0]
    df = _build(closes, [1000.0] * (HIST_LEN + 1))
    st = vrm.evaluate(df, win=W)
    for key in ("price_region", "volume_tier", "vol_ratio", "dist_to_high_pct", "dist_to_low_pct", "action"):
        assert key in st
