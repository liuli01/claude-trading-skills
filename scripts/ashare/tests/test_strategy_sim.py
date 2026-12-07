"""整条链路策略回测测试（TDD red）。

覆盖：
- gate_replay：闸门逐日回放（日期切片无前视、amount→volume、等级输出）
- strategy_sim：突破计划原生出场（止损/2R/3R/T+20 兜底、止损优先、跳空成交、
  一字涨停跳过、闸门过滤）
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
    REPO_ROOT / "skills" / "ashare-market-gate" / "scripts",
    REPO_ROOT / "skills" / "ashare-breakout-planner" / "scripts",
):
    sys.path.insert(0, str(_p))

import gate_replay as gre  # noqa: E402
import strategy_sim as ssim  # noqa: E402


def _bars(rows: list[tuple]) -> pd.DataFrame:
    """rows: (date, open, high, low, close)。volume 给常数，供涨停检测用。"""
    n = len(rows)
    df = pd.DataFrame(
        rows, columns=["date", "open", "high", "low", "close"]
    )
    df["date"] = pd.to_datetime(df["date"])
    df["volume"] = np.full(n, 1e6)
    return df.reset_index(drop=True)


def _make_quiet(n: int = 30, price: float = 100.0) -> pd.DataFrame:
    """构造一段横盘的合成日线（date 从 2026-01-01 起，逐日）。"""
    dates = pd.date_range("2026-01-01", periods=n, freq="D")
    return pd.DataFrame(
        {
            "date": dates,
            "open": price,
            "high": price * 1.01,
            "low": price * 0.99,
            "close": price,
            "volume": np.full(n, 1e6),
        }
    )


# ── gate_replay ─────────────────────────────────────────────

def test_gate_for_day_slices_no_lookahead():
    """gate_for_day 只用 date <= day 的切片（无前视）。"""
    idx = _make_quiet(60)
    idx["date"] = pd.date_range("2026-01-01", periods=60, freq="D")
    # 构造一个能触发风险分级的后段：连续放量下跌
    idx.loc[40:, "close"] = 90.0
    idx.loc[40:, "open"] = 92.0
    idx.loc[40:, "high"] = 92.0
    idx.loc[40:, "low"] = 88.0
    idx.loc[40:, "volume"] = 2e6
    bars_map = {"sh000001": idx, "sz399006": idx.copy(), "sh000688": idx.copy()}
    day = pd.Timestamp("2026-02-15")
    row = gre.gate_for_day(day, bars_map)
    assert row["level"] in ("NORMAL", "CAUTION", "HIGH", "SEVERE")
    assert row["cap"] in (100, 60, 30, 0)
    # 等级必须与 cap 映射一致
    assert row["cap"] == {"NORMAL": 100, "CAUTION": 60, "HIGH": 30, "SEVERE": 0}[row["level"]]


def test_gate_uses_amount_as_volume():
    """本地指数 CSV 的 amount 列应被映射为闸门所需的 volume。"""
    assert "volume" in gre.load_index_bars().get("sh000001", pd.DataFrame()).columns


# ── strategy_sim ───────────────────────────────────────────

def test_stop_loss_r_minus1():
    """正常止损：盘中触及止损 → R 倍数 ≈ -1。"""
    # 信号日 close=100，pivot=100，final_depth=5 → stop_pct=6 → stop=94
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),   # 信号日
        ("2026-01-06", 100, 101, 99, 100),   # 入场日 open=100
        ("2026-01-07", 99, 100, 93, 96),     # 盘中低 93 < stop 94 → 止损
        ("2026-01-08", 95, 96, 94, 95),
    ])
    res = ssim.simulate_trade("000001", 0, bars, pivot=100.0, final_depth_pct=5.0)
    assert res is not None
    assert res["exit_reason"] == "stop"
    assert res["r_multiple"] == pytest.approx(-1.0, abs=0.05)


def test_target_2r():
    """触及 2R 止盈 → R 倍数 ≈ +2。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),   # 信号日 close=100
        ("2026-01-06", 100, 101, 99, 100),   # 入场 open=100
        ("2026-01-07", 101, 112, 100, 111),  # high 112 >= 100+2*6=112 → 2R
        ("2026-01-08", 111, 112, 110, 111),
    ])
    res = ssim.simulate_trade("000001", 0, bars, pivot=100.0, final_depth_pct=5.0)
    assert res["exit_reason"] == "2R"
    assert res["r_multiple"] == pytest.approx(2.0, abs=0.05)


def test_target_3r():
    """触及 3R 止盈 → R 倍数 ≈ +3。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),
        ("2026-01-06", 100, 101, 99, 100),   # 入场 open=100
        ("2026-01-07", 101, 118, 100, 117),  # high 118 >= 100+3*6=118 → 3R
        ("2026-01-08", 117, 118, 116, 117),
    ])
    res = ssim.simulate_trade("000001", 0, bars, pivot=100.0, final_depth_pct=5.0)
    assert res["exit_reason"] == "3R"
    assert res["r_multiple"] == pytest.approx(3.0, abs=0.05)


def test_stop_priority_when_both_hit():
    """同一根K线同时穿越止损与止盈 → 保守口径止损优先。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),
        ("2026-01-06", 100, 101, 99, 100),   # 入场 open=100
        ("2026-01-07", 98, 120, 90, 118),    # low 90 < 94 且 high 120 > 112 → 止损
        ("2026-01-08", 100, 101, 99, 100),
    ])
    res = ssim.simulate_trade("000001", 0, bars, pivot=100.0, final_depth_pct=5.0)
    assert res["exit_reason"] == "stop"


def test_gap_down_below_stop():
    """跳空低开直接跌破止损 → 按开盘价成交，R < -1。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),
        ("2026-01-06", 100, 101, 99, 100),   # 入场 open=100，stop 94
        ("2026-01-07", 90, 91, 89, 90),      # 开盘 90 已 < 94 → 开盘即止损
        ("2026-01-08", 90, 91, 89, 90),
    ])
    res = ssim.simulate_trade("000001", 0, bars, pivot=100.0, final_depth_pct=5.0)
    assert res["exit_reason"] == "stop"
    assert res["r_multiple"] < -1.0  # 跳空损失 > 1R


def test_t20_timeout():
    """20 日内未触发任何出场 → T+20 收盘兜底。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),   # 信号日
        ("2026-01-06", 100, 101, 99, 100),   # 入场 open=100
    ] + [(f"2026-01-{7+i:02d}", 101, 102, 100, 101) for i in range(25)])
    res = ssim.simulate_trade("000001", 0, bars, pivot=100.0, final_depth_pct=5.0)
    assert res is not None
    assert res["exit_reason"] == "T+20"
    assert res["hold_days"] == 20


def test_limit_up_untradable_skipped():
    """入场日一字涨停（open==high==low==close 且 ≥ 涨停价）→ 跳过。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),   # 信号日 close=100
        ("2026-01-06", 110, 110, 110, 110),  # 一字涨停 10%（主板）
        ("2026-01-07", 111, 112, 110, 111),
    ])
    res = ssim.simulate_trade("000001", 0, bars, pivot=100.0, final_depth_pct=5.0)
    assert res is None  # 买不进，跳过


def test_run_strategy_gate_filter():
    """闸门 SEVERE 日信号被过滤，NORMAL 日保留。"""
    events = pd.DataFrame([
        {"code": "000001", "name": "测试", "source": "vcp", "signal_date": "2026-01-05",
         "idx": 0, "grade": "A", "pivot": 100.0, "final_depth_pct": 5.0},
        {"code": "000002", "name": "测试2", "source": "vcp", "signal_date": "2026-01-06",
         "idx": 0, "grade": "A", "pivot": 100.0, "final_depth_pct": 5.0},
    ])
    bars_map = {
        "000001": _bars([
            ("2026-01-05", 100, 101, 99, 100),
            ("2026-01-06", 100, 101, 99, 100),
            ("2026-01-07", 101, 112, 100, 111),
            ("2026-01-08", 111, 112, 110, 111),
        ]),
        "000002": _bars([
            ("2026-01-06", 100, 101, 99, 100),
            ("2026-01-07", 100, 101, 99, 100),
            ("2026-01-08", 101, 112, 100, 111),
            ("2026-01-09", 111, 112, 110, 111),
        ]),
    }
    gate_daily = pd.DataFrame([
        {"date": "2026-01-05", "level": "NORMAL", "cap": 100},
        {"date": "2026-01-06", "level": "SEVERE", "cap": 0},
    ])
    trades = ssim.run_strategy(events, bars_map, gate_daily)
    # 只有 000001（NORMAL 日）入场；000002 因 SEVERE 被过滤
    assert len(trades) == 1
    assert trades[0]["code"] == "000001"
