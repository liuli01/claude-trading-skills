"""修复方向回测测试（TDD red）。

覆盖 strategy_fix_sim：
- find_breakout_entry：盘中上穿 pivot 按 pivot 成交；开盘高于 pivot 按开盘价；
  有效期内未上穿 → None；一字涨停日不可成交继续等；追高上限放弃
- find_volume_confirm_entry：close>pivot 且量≥1.5×前20日均量 → 次日开盘入场
- simulate_variant：entry 锚定止损（risk=entry−stop=entry×sp%）；
  breakout+entry 锚定组合；基线口径与 strategy_sim 一致
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
for _p in (
    REPO_ROOT / "scripts" / "ashare" / "backtest",
    REPO_ROOT / "skills" / "ashare-breakout-planner" / "scripts",
):
    sys.path.insert(0, str(_p))

import strategy_fix_sim as sfx  # noqa: E402


def _bars(rows: list[tuple], vol: float = 1e6) -> pd.DataFrame:
    """rows: (date, open, high, low, close)。"""
    df = pd.DataFrame(rows, columns=["date", "open", "high", "low", "close"])
    df["date"] = pd.to_datetime(df["date"])
    df["volume_lots"] = np.full(len(rows), vol)
    return df.reset_index(drop=True)


# ── find_breakout_entry ─────────────────────────────────────

def test_breakout_entry_fills_at_pivot_intraday():
    """开盘低于 pivot、盘中上穿 → 按 pivot 成交。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),   # 信号日
        ("2026-01-06", 100, 104, 99, 103),   # open 100 < pivot 102, high 104 ≥ 102
        ("2026-01-07", 103, 105, 102, 104),
    ])
    res = sfx.find_breakout_entry("000001", 0, bars, pivot=102.0)
    assert res is not None
    entry_idx, entry = res
    assert entry_idx == 1
    assert entry == pytest.approx(102.0)


def test_breakout_entry_gap_up_fills_at_open():
    """开盘已高于 pivot → 按开盘价成交。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),
        ("2026-01-06", 103, 104, 102, 103),  # open 103 > pivot 102
    ])
    res = sfx.find_breakout_entry("000001", 0, bars, pivot=102.0)
    assert res == (1, pytest.approx(103.0))


def test_breakout_entry_expires_without_cross():
    """有效期（10 交易日）内 high 始终 < pivot → 无交易。"""
    rows = [("2026-01-05", 100, 101, 99, 100)] + [
        (f"2026-01-{6+i:02d}", 100, 101.5, 99, 100) for i in range(15)
    ]
    bars = _bars(rows)
    assert sfx.find_breakout_entry("000001", 0, bars, pivot=102.0) is None


def test_breakout_entry_one_word_limit_up_not_filled():
    """一字涨停日（o==h==l==c 且高于 pivot）买不进 → 当日跳过，后续日仍可成交。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),   # 信号日 close=100
        ("2026-01-06", 110, 110, 110, 110),  # 一字涨停（主板 +10%），open 110 > pivot 102
        ("2026-01-07", 111, 113, 108, 112),  # 次日可成交，open 111 > pivot
    ])
    res = sfx.find_breakout_entry("000001", 0, bars, pivot=102.0)
    assert res is not None
    entry_idx, entry = res
    assert entry_idx == 2
    assert entry == pytest.approx(111.0)


def test_breakout_entry_chase_cap_abandons():
    """开盘超 pivot 5%（追高上限）→ 放弃该交易。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),
        ("2026-01-06", 108, 109, 107, 108),  # open 108 > 102×1.05=107.1
    ])
    assert sfx.find_breakout_entry("000001", 0, bars, pivot=102.0, chase_cap_pct=5.0) is None
    # 不设上限则按开盘价成交
    assert sfx.find_breakout_entry("000001", 0, bars, pivot=102.0) == (1, pytest.approx(108.0))


# ── find_volume_confirm_entry ───────────────────────────────

def test_volume_confirm_entry():
    """close>pivot 且当日量 ≥1.5×前20日均量 → 确认日次日开盘入场。"""
    rows = [(f"2025-12-{i+1:02d}", 100, 101, 99, 100) for i in range(20)]  # 前20日地量
    rows += [
        ("2026-01-05", 100, 101, 99, 100),   # 信号日 idx=20
        ("2026-01-06", 101, 104, 100, 103),  # close 103 > pivot 102，放量
        ("2026-01-07", 103, 105, 102, 104),  # 入场日 open=103
    ]
    bars = _bars(rows, vol=1e6)
    bars.loc[21, "volume_lots"] = 2e6  # 确认日 2× 均量
    res = sfx.find_volume_confirm_entry(20, bars, pivot=102.0)
    assert res is not None
    entry_idx, entry = res
    assert entry_idx == 22
    assert entry == pytest.approx(103.0)


def test_volume_confirm_rejects_low_volume():
    """收盘过 pivot 但量能不足 → 不确认。"""
    rows = [(f"2025-12-{i+1:02d}", 100, 101, 99, 100) for i in range(20)]
    rows += [
        ("2026-01-05", 100, 101, 99, 100),   # 信号日
        ("2026-01-06", 101, 104, 100, 103),  # close>pivot 但量平
        ("2026-01-07", 103, 105, 102, 104),
    ]
    bars = _bars(rows, vol=1e6)
    assert sfx.find_volume_confirm_entry(20, bars, pivot=102.0) is None


# ── simulate_variant：止损锚定 ──────────────────────────────

def test_entry_anchored_stop_bounds_risk():
    """entry 锚定止损：entry 高于 pivot 时，真实风险 = entry×sp%，而非放大。

    entry=110（pivot=100 上方追高 10%），final_depth=5 → sp=6%。
    pivot 锚定 stop=94（真实风险 14.5%）；entry 锚定 stop=103.4（风险恰 6%）。
    盘中跌至 103 触发止损：entry 锚定 R≈-1，pivot 锚定 R≈-0.48。
    """
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),   # 信号日
        ("2026-01-06", 110, 111, 109, 110),  # 入场日 open=110（gap 过 pivot）
        ("2026-01-07", 108, 109, 103, 105),  # low 103 < entry止损103.4，但 > pivot止损94
        ("2026-01-08", 105, 106, 104, 105),
    ])
    res_entry = sfx.simulate_variant(
        "000001", 0, bars, pivot=100.0, final_depth_pct=5.0,
        entry_mode="next_open", stop_anchor="entry",
    )
    assert res_entry["exit_reason"] == "stop"
    assert res_entry["r_multiple"] == pytest.approx(-1.0, abs=0.06)
    res_pivot = sfx.simulate_variant(
        "000001", 0, bars, pivot=100.0, final_depth_pct=5.0,
        entry_mode="next_open", stop_anchor="pivot",
    )
    # pivot 锚定：止损 94 远未触及 → 不止损
    assert res_pivot["exit_reason"] != "stop"


def test_breakout_entry_variant_hits_2r():
    """breakout 入场 + pivot 止损：entry=pivot 时 R 口径与基线一致。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),   # 信号日
        ("2026-01-06", 100, 102.5, 99, 101), # 盘中上穿 pivot=102 → entry=102
        ("2026-01-07", 103, 115, 102, 114),  # stop=102×0.94=95.88, 2R=102+2×6.12=114.24
        ("2026-01-08", 114, 115, 113, 114),
    ])
    res = sfx.simulate_variant(
        "000001", 0, bars, pivot=102.0, final_depth_pct=5.0,
        entry_mode="breakout", stop_anchor="pivot",
    )
    assert res["entry"] == pytest.approx(102.0)
    assert res["exit_reason"] == "2R"
    assert res["r_multiple"] == pytest.approx(2.0, abs=0.06)


def test_breakout_no_trade_returns_none():
    """breakout 模式下未上穿 → 整笔无交易（None）。"""
    rows = [("2026-01-05", 100, 101, 99, 100)] + [
        (f"2026-01-{6+i:02d}", 100, 101, 99, 100) for i in range(15)
    ]
    bars = _bars(rows)
    assert sfx.simulate_variant(
        "000001", 0, bars, pivot=102.0, final_depth_pct=5.0,
        entry_mode="breakout", stop_anchor="pivot",
    ) is None


# ── 混合锚定止损：max(pivot×(1−sp), entry×(1−max_risk%)) ──

def test_mixed_anchor_near_pivot_uses_pivot_stop():
    """entry 贴近 pivot 时，pivot 止损在 7% 封顶内 → 混合锚定退化为 pivot 止损。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),
        ("2026-01-06", 101, 102, 100, 101),  # next_open entry=101（pivot=100 上方 1%）
        ("2026-01-07", 100, 101, 93.5, 95),  # low 93.5 < pivot止损94 → 止损
    ])
    res = sfx.simulate_variant(
        "000001", 0, bars, pivot=100.0, final_depth_pct=5.0,
        entry_mode="next_open", stop_anchor="mixed",
    )
    # pivot 止损 94；7% 封顶 = 101×0.93 = 93.93 → max(94, 93.93) = 94
    assert res["stop"] == 94.0
    assert res["exit_reason"] == "stop"


def test_mixed_anchor_caps_gap_risk():
    """大幅跳空时混合锚定把真实风险封顶在 7%（而非 pivot 锚定的 16%）。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),
        ("2026-01-06", 116, 117, 115, 116),  # open 116 > pivot 100（gap 16%）
        ("2026-01-07", 110, 111, 107, 108),  # low 107 < 116×0.93=107.88 → 止损
    ])
    res = sfx.simulate_variant(
        "000001", 0, bars, pivot=100.0, final_depth_pct=5.0,
        entry_mode="breakout", stop_anchor="mixed",
    )
    # pivot 止损=94（真实风险 19%）；混合锚定 stop=max(94, 107.88)=107.88
    assert res["stop"] == 107.88
    assert res["exit_reason"] == "stop"
    assert res["r_multiple"] == pytest.approx(-1.0, abs=0.06)
    # pivot 锚定对照：low 107 远高于 94，不止损
    res_p = sfx.simulate_variant(
        "000001", 0, bars, pivot=100.0, final_depth_pct=5.0,
        entry_mode="breakout", stop_anchor="pivot",
    )
    assert res_p["exit_reason"] != "stop"
