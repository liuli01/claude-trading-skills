"""计划执行跟踪器测试（TDD red）。

track_plans：从计划 JSON + 日线确定性推导每个 buy-stop 计划的状态机：
PENDING（未上穿，有效期内）→ FILLED（成交，entry 锚定止损）→ EXITED（stop/2R/3R/T+20）
分支：EXPIRED（有效期过未成交）、CANCELLED（开盘超追高上限放弃）。
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "ashare"))

import track_plans as tp  # noqa: E402


def _bars(rows: list[tuple]) -> pd.DataFrame:
    """rows: (date, open, high, low, close)。"""
    df = pd.DataFrame(rows, columns=["date", "open", "high", "low", "close"])
    df["date"] = pd.to_datetime(df["date"])
    df["volume_lots"] = np.full(len(rows), 1e6)
    return df.reset_index(drop=True)


def _plan(**over) -> dict:
    base = {
        "plan_date": "2026-01-05",
        "code": "000001",
        "name": "测试股",
        "entry": 102.0,      # buy-stop 挂单价 = pivot
        "stop_pct": 6.0,
        "chase_cap_pct": 5.0,
        "valid_days": 10,
        "actionable": True,
    }
    base.update(over)
    return base


def test_pending_within_validity():
    """未上穿且有效期内 → PENDING，报剩余有效天数。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),   # 计划日
        ("2026-01-06", 100, 101, 99, 100),
        ("2026-01-07", 100, 101, 99, 100),   # 最新
    ])
    st = tp.track_plan(_plan(), bars)
    assert st["status"] == "PENDING"
    assert st["days_left"] == 8


def test_fill_at_pivot_then_holding():
    """盘中上穿 pivot → 按 pivot 成交，未触发出场 → FILLED 含浮动盈亏。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),   # 计划日
        ("2026-01-06", 100, 103, 99, 102.5), # high 103 ≥ 102 → entry=102
        ("2026-01-07", 103, 104, 102, 103.5),# 最新收盘 103.5
    ])
    st = tp.track_plan(_plan(), bars)
    assert st["status"] == "FILLED"
    assert st["entry_price"] == pytest.approx(102.0)
    assert st["entry_date"] == "2026-01-06"
    # entry 锚定止损：102×0.94 = 95.88
    assert st["stop"] == pytest.approx(95.88, abs=0.01)
    assert st["unrealized_r"] == pytest.approx((103.5 / 102 - 1) * 100 / 6 - 0.10 / 6, abs=0.05)


def test_gap_fill_mixed_anchored_stop():
    """跳空高开成交 → 混合锚定止损：max(pivot×(1−sp), 成交价×0.93)。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),
        ("2026-01-06", 104, 105, 103, 104),  # open 104 > pivot 102，未超追高上限 107.1
        ("2026-01-07", 103, 104, 96, 97),    # low 96 < stop 96.72 → 止损
    ])
    st = tp.track_plan(_plan(), bars)
    assert st["entry_price"] == pytest.approx(104.0)
    # max(102×0.94=95.88, 104×0.93=96.72) = 96.72
    assert st["stop"] == pytest.approx(96.72, abs=0.01)
    assert st["status"] == "EXITED"
    assert st["exit_reason"] == "stop"


def test_chase_cap_cancels_plan():
    """开盘超 pivot 5%（追高上限）→ CANCELLED。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),
        ("2026-01-06", 108, 109, 107, 108),  # open 108 > 102×1.05
    ])
    st = tp.track_plan(_plan(), bars)
    assert st["status"] == "CANCELLED"


def test_expired_without_cross():
    """10 个交易日内未上穿 → EXPIRED。"""
    rows = [("2026-01-05", 100, 101, 99, 100)] + [
        (f"2026-01-{6+i:02d}", 100, 101, 99, 100) for i in range(12)
    ]
    st = tp.track_plan(_plan(), _bars(rows))
    assert st["status"] == "EXPIRED"


def test_one_word_limit_up_not_filled():
    """一字涨停日不成交，次日正常成交。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),
        ("2026-01-06", 110, 110, 110, 110),  # 一字涨停（主板 10%）
        ("2026-01-07", 111, 113, 108, 112),  # open 111 > 102×1.05 → 超追高上限？
    ])
    # 111 > 107.1 → CANCELLED（追高上限在成交日判定）
    st = tp.track_plan(_plan(), bars)
    assert st["status"] == "CANCELLED"
    # 放宽追高上限后应成交在 111
    st2 = tp.track_plan(_plan(chase_cap_pct=None), bars)
    assert st2["status"] == "FILLED"
    assert st2["entry_price"] == pytest.approx(111.0)


def test_exit_2r():
    """成交后触及 2R → EXITED/2R，R≈+2。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),
        ("2026-01-06", 100, 103, 99, 102.5), # entry=102, stop=95.88, 2R=102+2×6.12=114.24
        ("2026-01-07", 103, 115, 102, 114),  # high 115 ≥ 114.24 → 2R
    ])
    st = tp.track_plan(_plan(), bars)
    assert st["status"] == "EXITED"
    assert st["exit_reason"] == "2R"
    assert st["r_multiple"] == pytest.approx(2.0, abs=0.06)


def test_t20_timeout_exit():
    """持有满 20 个交易日未触发 → EXITED/T+20。"""
    rows = [
        ("2026-01-05", 100, 101, 99, 100),
        ("2026-01-06", 100, 103, 99, 102.5),  # entry=102
    ] + [(f"2026-01-{7+i:02d}", 103, 104, 101, 103) for i in range(25)]
    st = tp.track_plan(_plan(), _bars(rows))
    assert st["status"] == "EXITED"
    assert st["exit_reason"] == "T+20"


def test_non_actionable_plan_flagged():
    """非 RISK_ON 日生成的计划（actionable=False）正常跟踪但保留标记。"""
    bars = _bars([
        ("2026-01-05", 100, 101, 99, 100),
        ("2026-01-06", 100, 103, 99, 102.5),
        ("2026-01-07", 103, 104, 102, 103.5),
    ])
    st = tp.track_plan(_plan(actionable=False), bars)
    assert st["status"] == "FILLED"
    assert st["actionable"] is False


def test_empty_plan_files_exit_zero(tmp_path):
    """计划文件存在但窗口内无计划（空仓日）→ 正常出空报告，退出码 0。"""
    (tmp_path / "ashare_breakout_plans_20261207.json").write_text(
        '{"date": "20261207", "plans": []}', encoding="utf-8"
    )
    out = tmp_path / "out"
    rc = tp.main(["--plans-dir", str(tmp_path), "--output-dir", str(out)])
    assert rc == 0
    assert next(out.glob("ashare_plan_tracker_*.md")).exists()


def test_no_plan_files_exit_one(tmp_path):
    """计划文件不存在（plan_breakouts 未跑）→ 退出码 1。"""
    assert tp.main(["--plans-dir", str(tmp_path), "--output-dir", str(tmp_path / "o")]) == 1
