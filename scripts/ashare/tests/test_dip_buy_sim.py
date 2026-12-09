"""dip_buy_sim 大跌次日低开买入回测测试（TDD 先行）。

固定规格（收官回测，不再切网格）：
- 信号日 T：盘中 low 或收盘 ≤ 前收×(1+drop_th)（默认 -3%）
- 低点过滤：T 日收盘 ≤ 前 low_win 日最低收盘 ×(1+low_band)（默认 30 日 ±3%）
- 量能过滤可选：T 日量比 ≥ vol_th（None 不过滤）
- 入场：T+1 低开（open < T 日收盘）→ 按 T+1 开盘价买入，否则信号作废
- 出场：T+2 起（T+1 规则买入当日不可卖）盘中涨 target_pct（默认 +3%）止盈，
  高开过目标按开盘价；window 日内未触发按收盘退出（TIME）
- 可选止损：T+2 起检查（T+1 买入日同样不可卖）
- 单笔持仓：持仓期内新信号跳过；成本往返 cost_pct
"""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backtest"))

import dip_buy_sim as ds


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


def _base(n=45):
    # days 0-39: 缓慢下行至低位（100 → 96.1）；day40 起构造信号
    closes = [100.0 - i * 0.1 for i in range(n)]
    opens = list(closes)
    highs = [c * 1.005 for c in closes]
    lows = [c * 0.995 for c in closes]
    amounts = [1000.0] * n
    return opens, highs, lows, closes, amounts


def test_signal_drop_and_low_filter():
    opens, highs, lows, closes, amounts = _base()
    # day40: 前收 96.1，low 92.9（-3.3%）触发，收盘 95.0（仍处 30 日低点带内）
    lows[40] = closes[39] * 0.967
    closes[40] = closes[39] * 0.989
    df = _bars(opens, highs, lows, closes, amounts)
    sig = ds.find_signals(df, low_win=30, low_band=0.03, drop_th=-3.0)
    assert sig.iloc[40]
    assert not sig.iloc[39]


def test_signal_rejected_when_not_low_position():
    opens, highs, lows, closes, amounts = _base()
    # day40 反弹大涨，day41 大跌但收盘远高于 30 日低点带
    closes[40] = closes[39] * 1.10
    lows[41] = closes[40] * 0.96  # 盘中 -4%
    closes[41] = closes[40] * 0.97
    df = _bars(opens, highs, lows, closes, amounts)
    sig = ds.find_signals(df, low_win=30, low_band=0.03, drop_th=-3.0)
    assert not sig.iloc[41]


def test_volume_filter():
    opens, highs, lows, closes, amounts = _base()
    lows[40] = closes[39] * 0.967
    closes[40] = closes[39] * 0.989
    amounts[40] = 700.0  # 缩量 → 放量组不发信号
    df = _bars(opens, highs, lows, closes, amounts)
    sig_all = ds.find_signals(df, low_win=30, low_band=0.03, drop_th=-3.0)
    sig_vol = ds.find_signals(df, low_win=30, low_band=0.03, drop_th=-3.0, vol_th=1.2)
    assert sig_all.iloc[40]
    assert not sig_vol.iloc[40]


def _trade_df():
    opens, highs, lows, closes, amounts = _base(48)
    # day40 信号日：前收 96.1，low 92.9，close 95.0
    lows[40] = closes[39] * 0.967
    closes[40] = closes[39] * 0.989
    opens[40] = closes[39] * 0.99
    highs[40] = closes[39] * 1.00
    # day41 低开（open < 95.0）→ 入场价
    opens[41] = closes[40] * 0.985
    highs[41] = opens[41] * 1.005
    lows[41] = opens[41] * 0.99
    closes[41] = opens[41] * 1.002
    # day42-47 横盘
    for j in range(42, 48):
        opens[j] = closes[j - 1]
        highs[j] = opens[j] * 1.005
        lows[j] = opens[j] * 0.995
        closes[j] = opens[j] * 1.001
    return _bars(opens, highs, lows, closes, amounts)


def test_entry_t1_open_when_low_open():
    df = _trade_df()
    sig = ds.find_signals(df, low_win=30, low_band=0.03, drop_th=-3.0)
    trades = ds.simulate(df, sig, target_pct=3.0, window=5, cost_pct=0.0)
    assert len(trades) == 1
    t = trades[0]
    assert t["entry_price"] == round(df["close"].iloc[40] * 0.985, 2)
    assert t["entry_date"] == str(df["date"].iloc[41].date())


def test_skip_when_not_low_open():
    df = _trade_df()
    df.loc[41, "open"] = df["close"].iloc[40] * 1.01  # T+1 高开 → 信号作废
    sig = ds.find_signals(df, low_win=30, low_band=0.03, drop_th=-3.0)
    trades = ds.simulate(df, sig, target_pct=3.0, window=5, cost_pct=0.0)
    assert len(trades) == 0


def test_t1_rule_no_exit_on_entry_day():
    df = _trade_df()
    entry = df["close"].iloc[40] * 0.985
    df.loc[41, "high"] = entry * 1.05  # 买入日盘中已超 +3%，但 T+1 规则不能卖
    sig = ds.find_signals(df, low_win=30, low_band=0.03, drop_th=-3.0)
    trades = ds.simulate(df, sig, target_pct=3.0, window=5, cost_pct=0.0)
    t = trades[0]
    assert t["exit_reason"] != "TARGET" or t["exit_date"] != str(df["date"].iloc[41].date())


def test_target_next_day_and_gap_up():
    df = _trade_df()
    entry = df["close"].iloc[40] * 0.985
    tp = entry * 1.03
    # T+2（day42）盘中 high 过目标
    df.loc[42, "high"] = tp * 1.001
    sig = ds.find_signals(df, low_win=30, low_band=0.03, drop_th=-3.0)
    trades = ds.simulate(df, sig, target_pct=3.0, window=5, cost_pct=0.0)
    t = trades[0]
    assert t["exit_reason"] == "TARGET"
    assert t["exit_price"] == pytest.approx(round(tp, 2), abs=0.02)
    # 另造高开直接过目标：按开盘价
    df2 = _trade_df()
    df2.loc[42, "open"] = tp * 1.005
    df2.loc[42, "high"] = tp * 1.01
    trades2 = ds.simulate(df2, sig, target_pct=3.0, window=5, cost_pct=0.0)
    assert trades2[0]["exit_price"] == pytest.approx(round(tp * 1.005, 2), abs=0.02)


def test_time_exit_window_close():
    df = _trade_df()
    sig = ds.find_signals(df, low_win=30, low_band=0.03, drop_th=-3.0)
    trades = ds.simulate(df, sig, target_pct=3.0, window=5, cost_pct=0.0)
    t = trades[0]
    # 入场 day41，可卖窗口 day42-46（5 日），全部横盘未触发 → day46 收盘退出
    assert t["exit_reason"] == "TIME"
    assert t["exit_date"] == str(df["date"].iloc[46].date())


def test_stop_variant():
    df = _trade_df()
    entry = df["close"].iloc[40] * 0.985
    df.loc[42, "low"] = entry * 0.93  # T+2 破 -5% 止损（94.07）
    sig = ds.find_signals(df, low_win=30, low_band=0.03, drop_th=-3.0)
    trades = ds.simulate(df, sig, target_pct=3.0, window=5, stop_pct=5.0, cost_pct=0.0)
    t = trades[0]
    assert t["exit_reason"] == "STOP"
    assert t["exit_price"] == round(entry * 0.95, 2)


def test_overlap_skipped():
    df = _trade_df()
    # day43 再构造一个信号日（持仓期内）
    df.loc[43, "low"] = df["close"].iloc[42] * 0.96
    df.loc[43, "close"] = df["close"].iloc[42] * 0.985
    sig = ds.find_signals(df, low_win=30, low_band=0.03, drop_th=-3.0)
    assert sig.iloc[40] and sig.iloc[43]
    trades = ds.simulate(df, sig, target_pct=3.0, window=5, cost_pct=0.0)
    assert len(trades) == 1


def test_cost_applied():
    df = _trade_df()
    sig = ds.find_signals(df, low_win=30, low_band=0.03, drop_th=-3.0)
    free = ds.simulate(df, sig, target_pct=3.0, window=5, cost_pct=0.0)
    paid = ds.simulate(df, sig, target_pct=3.0, window=5, cost_pct=0.1)
    assert paid[0]["ret_pct"] == pytest.approx(free[0]["ret_pct"] - 0.1, abs=1e-6)


def test_no_lookahead_truncation():
    df = _trade_df()
    full = ds.find_signals(df, low_win=30, low_band=0.03, drop_th=-3.0)
    for i in range(40, len(df)):
        trunc = ds.find_signals(
            df.iloc[: i + 1], low_win=30, low_band=0.03, drop_th=-3.0
        )
        assert trunc.iloc[i] == full.iloc[i]
