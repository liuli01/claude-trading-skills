"""gap_buy_sim 低开低吸回测测试（TDD 先行）。

固定规格（收官回测）：
- 信号：当日开盘价 ≤ 前收×(1+gap_th)（低开阈值，默认 -1%）
- 入场：当日开盘价买入（低开即买，可执行口径）
- 出场：T+1（次日）盘中涨 target_pct（默认 +1%）止盈（高开过目标按开盘价），
  未触发按 T+1 收盘退出（TIME）
- T+1 规则：买入当日不可卖
- 可选止损：T+1 起检查（T+1 买入日不可卖）
- 单笔持仓：持仓期内新信号跳过；成本往返 cost_pct
"""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backtest"))

import gap_buy_sim as gs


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


def _base(n=10):
    closes = [100.0 + i * 0.1 for i in range(n)]
    opens = list(closes)
    highs = [c * 1.01 for c in closes]
    lows = [c * 0.99 for c in closes]
    amounts = [1000.0] * n
    return opens, highs, lows, closes, amounts


# ── 信号判定 ─────────────────────────────────────────────


def test_signal_low_open_threshold():
    opens, highs, lows, closes, amounts = _base(12)
    # day10: 前收 101.0，open 99.8（-1.19%）→ 低开≤-1% 触发
    opens[10] = closes[9] * 0.9881
    df = _bars(opens, highs, lows, closes, amounts)
    sig = gs.find_signals(df, gap_th=-1.0)
    assert sig.tolist() == [False] * 10 + [True, False]


def test_signal_rejected_when_shallow_open():
    opens, highs, lows, closes, amounts = _base(12)
    opens[10] = closes[9] * 0.995  # 低开 -0.5%，未到 -1%
    df = _bars(opens, highs, lows, closes, amounts)
    sig = gs.find_signals(df, gap_th=-1.0)
    assert not sig.iloc[10]


def test_signal_rejected_when_high_open():
    opens, highs, lows, closes, amounts = _base(12)
    opens[10] = closes[9] * 1.01  # 高开
    df = _bars(opens, highs, lows, closes, amounts)
    sig = gs.find_signals(df, gap_th=-1.0)
    assert not sig.iloc[10]


def test_signal_no_lookahead():
    opens, highs, lows, closes, amounts = _base(12)
    opens[10] = closes[9] * 0.985
    opens[11] = closes[10] * 0.985
    df = _bars(opens, highs, lows, closes, amounts)
    full = gs.find_signals(df, gap_th=-1.0)
    for i in range(10, len(df)):
        trunc = gs.find_signals(df.iloc[: i + 1], gap_th=-1.0)
        assert trunc.iloc[i] == full.iloc[i]


# ── 交易模拟 ─────────────────────────────────────────────


def _trade_df():
    opens, highs, lows, closes, amounts = _base(14)
    # day10 信号日：低开 -1.5%
    opens[10] = closes[9] * 0.985
    entry = opens[10]
    highs[10] = opens[10] * 1.005
    lows[10] = opens[10] * 0.99
    closes[10] = opens[10] * 1.0
    # day11-13 横盘（T+1 起）—— high 控制在 entry+0.5% 以内，确保不过 +1% 目标
    for j in range(11, 14):
        opens[j] = closes[j - 1]
        highs[j] = entry * 1.004
        lows[j] = opens[j] * 0.995
        closes[j] = opens[j] * 1.001
    return _bars(opens, highs, lows, closes, amounts)


def test_entry_at_signal_day_open():
    df = _trade_df()
    sig = gs.find_signals(df, gap_th=-1.0)
    trades = gs.simulate(df, sig, target_pct=1.0, cost_pct=0.0)
    assert len(trades) == 1
    t = trades[0]
    assert t["entry_price"] == round(df["open"].iloc[10], 2)
    assert t["entry_date"] == str(df["date"].iloc[10].date())


def test_target_next_day_and_intraday():
    df = _trade_df()
    entry = df["open"].iloc[10]
    tp = entry * 1.01
    # T+1（day11）盘中 high 过 +1%
    df.loc[11, "high"] = tp * 1.001
    sig = gs.find_signals(df, gap_th=-1.0)
    trades = gs.simulate(df, sig, target_pct=1.0, cost_pct=0.0)
    t = trades[0]
    assert t["exit_reason"] == "TARGET"
    assert t["exit_price"] == pytest.approx(round(tp, 2), abs=0.02)
    assert t["exit_date"] == str(df["date"].iloc[11].date())


def test_gap_up_open_exit():
    df = _trade_df()
    entry = df["open"].iloc[10]
    tp = entry * 1.01
    # T+1 高开直接过 +1%
    df.loc[11, "open"] = tp * 1.005
    df.loc[11, "high"] = tp * 1.01
    sig = gs.find_signals(df, gap_th=-1.0)
    trades = gs.simulate(df, sig, target_pct=1.0, cost_pct=0.0)
    t = trades[0]
    assert t["exit_reason"] == "TARGET"
    assert t["exit_price"] == pytest.approx(round(tp * 1.005, 2), abs=0.02)


def test_time_exit_t1_close():
    df = _trade_df()
    sig = gs.find_signals(df, gap_th=-1.0)
    trades = gs.simulate(df, sig, target_pct=1.0, cost_pct=0.0)
    t = trades[0]
    # T+1（day11）未触发 +1% → 收盘退出
    assert t["exit_reason"] == "TIME"
    assert t["exit_price"] == pytest.approx(df["close"].iloc[11], abs=0.01)
    assert t["hold_days"] == 1


def test_stop_variant():
    df = _trade_df()
    entry = df["open"].iloc[10]
    df.loc[11, "low"] = entry * 0.93  # T+1 下探破 -5% 止损
    sig = gs.find_signals(df, gap_th=-1.0)
    trades = gs.simulate(df, sig, target_pct=1.0, stop_pct=5.0, cost_pct=0.0)
    t = trades[0]
    assert t["exit_reason"] == "STOP"
    assert t["exit_price"] == pytest.approx(round(entry * 0.95, 2), abs=0.02)


def test_overlap_skipped():
    df = _trade_df()
    # day11 也低开 -1.5%（day10 持仓 T+1 出场日 = day11，持仓期内信号跳过）
    df.loc[11, "open"] = df["close"].iloc[10] * 0.985
    sig = gs.find_signals(df, gap_th=-1.0)
    assert sig.iloc[10] and sig.iloc[11]
    trades = gs.simulate(df, sig, target_pct=1.0, cost_pct=0.0)
    assert len(trades) == 1  # day11 信号被跳过（day10 持仓覆盖到 day11 出场）


def test_cost_applied():
    df = _trade_df()
    sig = gs.find_signals(df, gap_th=-1.0)
    free = gs.simulate(df, sig, target_pct=1.0, cost_pct=0.0)
    paid = gs.simulate(df, sig, target_pct=1.0, cost_pct=0.1)
    assert paid[0]["ret_pct"] == pytest.approx(free[0]["ret_pct"] - 0.1, abs=1e-6)


def test_volume_filter():
    df = _trade_df()
    df.loc[10, "amount"] = 500.0  # 缩量 → 放量组不发信号
    sig_all = gs.find_signals(df, gap_th=-1.0)
    sig_vol = gs.find_signals(df, gap_th=-1.0, vol_th=1.2)
    assert sig_all.iloc[10]
    assert not sig_vol.iloc[10]
