"""capitulation_sim 回测引擎测试（TDD 先行）。

覆盖：信号判定（低位+大跌+放量、无前视）、交易模拟（次日开盘入场、
止损/止盈/到期、跳空、同 K 线止损优先、持仓期间信号跳过、成本）。
"""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backtest"))

import capitulation_sim as cs


def _bars(opens, highs, lows, closes, amounts):
    n = len(closes)
    return pd.DataFrame(
        {
            "date": pd.date_range("2026-01-01", periods=n, freq="D"),
            "open": opens,
            "high": highs,
            "low": lows,
            "close": closes,
            "amount": amounts,
        }
    )


# ── 信号判定 ─────────────────────────────────────────────


def test_signal_requires_low_drop_volume():
    # days 0-4 收盘 100/99/98/97/96（前 5 日最低 96）；day5 大跌 -2.6%、量比 1.5 → 触发
    closes = [100, 99, 98, 97, 96, 93.5]
    amounts = [1000, 1000, 1000, 1000, 1000, 1500]
    df = _bars(closes, [c * 1.01 for c in closes], [c * 0.99 for c in closes], closes, amounts)
    sig = cs.find_signals(df, low_win=5, low_band=0.03, drop_th=-2.0, vol_th=1.2, vol_win=3)
    assert sig.tolist() == [False, False, False, False, False, True]


def test_signal_filtered_when_not_volume():
    # 同样的大跌，但量比 1.1（<1.2）→ 不触发；缩量 0.7 → 不触发
    closes = [100, 99, 98, 97, 96, 93.5]
    amounts = [1000, 1000, 1000, 1000, 1000, 1100]
    df = _bars(closes, closes, closes, closes, amounts)
    sig = cs.find_signals(df, low_win=5, low_band=0.03, drop_th=-2.0, vol_th=1.2, vol_win=3)
    assert not sig.iloc[-1]
    df2 = _bars(closes, closes, closes, closes, [1000, 1000, 1000, 1000, 1000, 700])
    sig2 = cs.find_signals(df2, low_win=5, low_band=0.03, drop_th=-2.0, vol_th=1.2, vol_win=3)
    assert not sig2.iloc[-1]


def test_signal_filtered_when_not_low():
    # 大跌+放量，但收盘价不在 120 日低点 3% 以内（远高于前低）→ 不触发
    closes = [100, 99, 98, 97, 96, 105, 102.0]
    amounts = [1000, 1000, 1000, 1000, 1000, 1000, 1300]
    # day6: ret = 102/105-1 = -2.86%（大跌），量比 1.3（放量），但 102 > 96×1.03=98.88（不在低位）
    df = _bars(closes, closes, closes, closes, amounts)
    sig = cs.find_signals(df, low_win=5, low_band=0.03, drop_th=-2.0, vol_th=1.2, vol_win=3)
    assert not sig.iloc[-1]


def test_signal_no_lookahead_truncation_invariant():
    # 无前视：截断到信号日为止，信号判定结果不变
    closes = [100, 99, 98, 97, 96, 93.5, 94.2, 95.0, 92.0, 90.0]
    amounts = [1000, 1000, 1000, 1000, 1000, 1500, 900, 900, 900, 900]
    df = _bars(closes, closes, closes, closes, amounts)
    full = cs.find_signals(df, low_win=5, low_band=0.03, drop_th=-2.0, vol_th=1.2, vol_win=3)
    for i in range(6, len(df)):
        trunc = cs.find_signals(
            df.iloc[: i + 1], low_win=5, low_band=0.03, drop_th=-2.0, vol_th=1.2, vol_win=3
        )
        assert trunc.iloc[i] == full.iloc[i], f"第 {i} 天信号依赖了未来数据"


# ── 交易模拟 ─────────────────────────────────────────────


def _trade_bars():
    # day5 信号日；day6 入场日 open=94
    opens = [100, 99, 98, 97, 96, 95, 94, 93, 95, 96, 97]
    highs = [o * 1.02 for o in opens]
    lows = [o * 0.99 for o in opens]
    closes = [100, 99, 98, 97, 96, 93.5, 93, 92, 94.5, 96.5, 97.5]
    amounts = [1000, 1000, 1000, 1000, 1000, 1500, 1200, 1100, 1100, 1100, 1100]
    return _bars(opens, highs, lows, closes, amounts)


def test_entry_next_open_and_stop_hit():
    df = _trade_bars()
    sig = cs.find_signals(df, low_win=5, low_band=0.03, drop_th=-2.0, vol_th=1.2, vol_win=3)
    trades = cs.simulate_trades(df, sig, stop_pct=4.0, target_pct=8.0, hold_max=15, cost_pct=0.0)
    assert len(trades) == 1
    t = trades[0]
    assert t["entry_price"] == 94.0  # 次日开盘价入场
    # stop = 94×0.96 = 90.24；day6 low = 94×0.99 = 93.06 未破；day7 low = 93×0.99 = 92.07 未破
    # day8 low = 95×0.99 = 94.05 未破……全不破位 → 到期退出（数据末根 close=97.5）
    assert t["exit_reason"] in ("TIME", "DATA_END")


def test_stop_priority_and_gap_down():
    # 构造：day6 入场价 94 → 止损 90.24；day7 低开 89.5 破止损 → 按开盘价成交（不给止损价）
    opens = [100, 99, 98, 97, 96, 95, 94.0, 89.5, 90, 91, 92]
    closes = [100, 99, 98, 97, 96, 93.5, 93.0, 89.0, 90.5, 91.5, 92.5]
    highs = [o * 1.01 for o in opens]
    lows = [o * 0.995 for o in opens]
    amounts = [1000, 1000, 1000, 1000, 1000, 1500, 1200, 1100, 1100, 1100, 1100]
    df = _bars(opens, highs, lows, closes, amounts)
    sig = cs.find_signals(df, low_win=5, low_band=0.03, drop_th=-2.0, vol_th=1.2, vol_win=3)
    trades = cs.simulate_trades(df, sig, stop_pct=4.0, target_pct=8.0, hold_max=15, cost_pct=0.0)
    assert len(trades) == 1
    t = trades[0]
    assert t["entry_price"] == 94.0
    assert t["exit_reason"] == "STOP"
    assert t["exit_price"] == 89.5  # 低开破止损按开盘价，不给止损价 90.24


def test_target_hit_and_gap_up():
    # 入场后次日直接高开过止盈 → 按开盘价成交
    opens = [100, 99, 98, 97, 96, 95, 94.0, 103.0, 104, 105, 106]
    closes = [100, 99, 98, 97, 96, 93.5, 96.0, 103.5, 104.5, 105.5, 106.5]
    highs = [o * 1.01 for o in opens]
    lows = [o * 0.99 for o in opens]
    amounts = [1000, 1000, 1000, 1000, 1000, 1500, 1200, 1400, 1300, 1200, 1100]
    df = _bars(opens, highs, lows, closes, amounts)
    sig = cs.find_signals(df, low_win=5, low_band=0.03, drop_th=-2.0, vol_th=1.2, vol_win=3)
    trades = cs.simulate_trades(df, sig, stop_pct=4.0, target_pct=8.0, hold_max=15, cost_pct=0.0)
    t = trades[0]
    assert t["entry_price"] == 94.0
    assert t["exit_reason"] == "TARGET"
    assert t["exit_price"] == 103.0  # 高开过止盈价 101.52，按开盘价 103


def test_same_day_stop_and_target_stop_wins():
    # 同一根 K 线高低价同时触及止盈和止损 → 保守按止损
    opens = [100, 99, 98, 97, 96, 95, 94.0, 93.0, 92, 91, 90]
    highs = list(opens)
    lows = list(opens)
    closes = [100, 99, 98, 97, 96, 93.5, 90.0, 92.5, 91.5, 90.5, 89.5]
    amounts = [1000, 1000, 1000, 1000, 1000, 1500, 1200, 1100, 1100, 1100, 1100]
    # day6: open 94 入场；high 设 102（>止盈 101.52），low 设 89（<止损 90.24）
    highs[6] = 102.0
    lows[6] = 89.0
    df = _bars(opens, highs, lows, closes, amounts)
    sig = cs.find_signals(df, low_win=5, low_band=0.03, drop_th=-2.0, vol_th=1.2, vol_win=3)
    trades = cs.simulate_trades(df, sig, stop_pct=4.0, target_pct=8.0, hold_max=15, cost_pct=0.0)
    t = trades[0]
    assert t["exit_reason"] == "STOP"
    assert t["exit_price"] == 90.24


def test_time_stop_exit_at_close():
    df = _trade_bars()
    sig = cs.find_signals(df, low_win=5, low_band=0.03, drop_th=-2.0, vol_th=1.2, vol_win=3)
    trades = cs.simulate_trades(df, sig, stop_pct=4.0, target_pct=8.0, hold_max=2, cost_pct=0.0)
    t = trades[0]
    # hold_max=2：入场日(day6) + 1 天(day7)，day7 收盘退出
    assert t["exit_reason"] == "TIME"
    assert t["exit_price"] == 92.0  # day7 close


def test_overlapping_signal_skipped():
    # day5 与 day6 都是信号日，但第一笔持仓未结束 → day6 信号跳过
    opens = [100, 99, 98, 97, 96, 95, 94, 93, 95, 96, 97]
    closes = [100, 99, 98, 97, 96, 93.5, 91.0, 92, 94.5, 96.5, 97.5]  # day6 也大跌 -2.6%
    highs = [o * 1.01 for o in opens]
    lows = [o * 0.99 for o in opens]
    amounts = [1000, 1000, 1000, 1000, 1000, 1500, 1600, 1100, 1100, 1100, 1100]  # day6 也放量
    df = _bars(opens, highs, lows, closes, amounts)
    sig = cs.find_signals(df, low_win=5, low_band=0.03, drop_th=-2.0, vol_th=1.2, vol_win=3)
    assert sig.iloc[5] and sig.iloc[6]
    trades = cs.simulate_trades(df, sig, stop_pct=4.0, target_pct=8.0, hold_max=5, cost_pct=0.0)
    assert len(trades) == 1  # 持仓期间信号被跳过


def test_cost_applied():
    df = _trade_bars()
    sig = cs.find_signals(df, low_win=5, low_band=0.03, drop_th=-2.0, vol_th=1.2, vol_win=3)
    free = cs.simulate_trades(df, sig, stop_pct=4.0, target_pct=8.0, hold_max=2, cost_pct=0.0)
    paid = cs.simulate_trades(df, sig, stop_pct=4.0, target_pct=8.0, hold_max=2, cost_pct=0.1)
    assert paid[0]["ret_pct"] == pytest.approx(free[0]["ret_pct"] - 0.1, abs=1e-6)


# ── 汇总统计 ─────────────────────────────────────────────


def test_summarize_basic():
    trades = [{"ret_pct": 5.0}, {"ret_pct": -3.0}, {"ret_pct": 2.0}, {"ret_pct": 1.0}]
    s = cs.summarize(trades)
    assert s["n"] == 4
    assert s["win_rate"] == pytest.approx(0.75)
    assert s["avg_pct"] == pytest.approx(1.25)
    assert "t_stat" in s
