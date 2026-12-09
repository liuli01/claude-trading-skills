"""scalp_sim 恐慌日抄底快进快出回测测试（TDD 先行）。

策略规格（用户指定）：
- 阶段性低点：收盘 ≤ 前 low_win 日最低收盘 ×1.03（30/60/120 日窗口参数化）
- 触发：盘中最低价 ≤ 前收 ×(1+trigger_th/100)（默认 -3%，盘中触价）
- 量能：缩量(<0.8)/放量(≥1.2)/全部 三组对照
- 入场：触发价 = 前收×(1+trigger_th/100)（限价买单口径，保守）
- 出场：T+1/T+2 盘中涨 target_pct（默认 +3%）卖出（高开过目标按开盘价）；
  到期未触发按 T+2 收盘退出（TIME）；可选止损（stop_pct=None 为无止损）
"""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backtest"))

import scalp_sim as ss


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


def test_intraday_trigger_and_low_filter():
    # days0-4 收盘 100/99/98/97/96；day5 前收 96，low=92.5（-3.65%）触发，close=94 仍在低位带内
    closes = [100, 99, 98, 97, 96, 94.0]
    lows = [c * 0.99 for c in closes]
    lows[5] = 92.5
    df = _bars(closes, closes, lows, closes, [1000] * 6)
    sig = ss.find_intraday_signals(df, low_win=5, low_band=0.03, trigger_th=-3.0)
    assert sig.tolist() == [False] * 5 + [True]


def test_intraday_trigger_miss_when_shallow():
    # 盘中只跌 -2.6%（low=93.5，前收 96）→ 未触 -3% 不发信号
    closes = [100, 99, 98, 97, 96, 94.0]
    lows = [c * 0.99 for c in closes]
    lows[5] = 93.5
    df = _bars(closes, closes, lows, closes, [1000] * 6)
    sig = ss.find_intraday_signals(df, low_win=5, low_band=0.03, trigger_th=-3.0)
    assert not sig.iloc[-1]


def test_intraday_low_window_filter():
    # 触发 -3%，但收盘远高于前低带（不在阶段性低点）→ 不发信号
    closes = [100, 99, 98, 97, 96, 104.0]
    lows = [c * 0.99 for c in closes]
    lows[5] = 96.0  # 前收 96 → low=96 是 0%？改为触发用例：day6
    closes.append(101.0)
    lows.append(97.88)  # 前收 104，97.88/104-1 = -5.88% 触发
    # 但 close 101 > 前 5 日最低(96)×1.03=98.88 → 不在低位带 → 不触发
    df = _bars(closes, closes, lows, closes, [1000] * 7)
    sig = ss.find_intraday_signals(df, low_win=5, low_band=0.03, trigger_th=-3.0)
    assert not sig.iloc[-1]


def test_intraday_volume_filter():
    closes = [100, 99, 98, 97, 96, 94.0]
    lows = [c * 0.99 for c in closes]
    lows[5] = 92.5
    df = _bars(closes, closes, lows, closes, [1000, 1000, 1000, 1000, 1000, 1500])
    sig_up = ss.find_intraday_signals(df, low_win=5, low_band=0.03, trigger_th=-3.0, vol_th=1.2, vol_win=3)
    assert sig_up.iloc[-1]  # 量比 1.5 放量组触发
    sig_down = ss.find_intraday_signals(df, low_win=5, low_band=0.03, trigger_th=-3.0, vol_below=0.8, vol_win=3)
    assert not sig_down.iloc[-1]  # 缩量组（量比 1.5 不 <0.8）不触发


def test_intraday_no_lookahead():
    closes = [100, 99, 98, 97, 96, 94.0, 93.0, 92.5, 95.0, 97.0]
    lows = [c * 0.99 for c in closes]
    lows[5] = 92.5
    lows[7] = 89.1  # day7 也触发（前收 93 → 89.1/93-1=-4.2%）
    df = _bars(closes, closes, lows, closes, [1000] * 10)
    full = ss.find_intraday_signals(df, low_win=5, low_band=0.03, trigger_th=-3.0)
    for i in range(5, len(df)):
        trunc = ss.find_intraday_signals(df.iloc[: i + 1], low_win=5, low_band=0.03, trigger_th=-3.0)
        assert trunc.iloc[i] == full.iloc[i]


# ── 交易模拟 ─────────────────────────────────────────────


def _scalp_df():
    # day5 信号日：前收 96 → 触发价 93.12
    opens = [100, 99, 98, 97, 96, 94.0, 94.5, 95.5, 96.5, 97.5]
    closes = [100, 99, 98, 97, 96, 94.0, 95.0, 96.0, 97.0, 98.0]
    highs = [o * 1.01 for o in opens]
    lows = [o * 0.995 for o in opens]
    lows[5] = 92.5  # 触发 -3%
    amounts = [1000, 1000, 1000, 1000, 1000, 1500, 1200, 1100, 1100, 1100]
    return _bars(opens, highs, lows, closes, amounts)


def test_entry_at_trigger_price():
    df = _scalp_df()
    sig = ss.find_intraday_signals(df, low_win=5, low_band=0.03, trigger_th=-3.0)
    trades = ss.simulate_scalp(df, sig, trigger_th=-3.0, target_pct=3.0, cost_pct=0.0)
    assert len(trades) == 1
    t = trades[0]
    assert t["entry_price"] == round(96 * 0.97, 2)  # 93.12
    assert t["entry_date"] == str(df["date"].iloc[5].date())


def test_target_next_day():
    df = _scalp_df()
    # day6 high 设 96.0 ≥ 目标 93.12×1.03 = 95.91 → T+1 止盈
    df.loc[6, "high"] = 96.0
    sig = ss.find_intraday_signals(df, low_win=5, low_band=0.03, trigger_th=-3.0)
    trades = ss.simulate_scalp(df, sig, trigger_th=-3.0, target_pct=3.0, cost_pct=0.0)
    t = trades[0]
    assert t["exit_reason"] == "TARGET"
    assert t["exit_price"] == round(96 * 0.97 * 1.03, 2)


def test_gap_up_open_exit():
    df = _scalp_df()
    df.loc[6, "open"] = 96.5  # T+1 高开过目标 95.91 → 按开盘价
    df.loc[6, "high"] = 97.0
    sig = ss.find_intraday_signals(df, low_win=5, low_band=0.03, trigger_th=-3.0)
    trades = ss.simulate_scalp(df, sig, trigger_th=-3.0, target_pct=3.0, cost_pct=0.0)
    t = trades[0]
    assert t["exit_reason"] == "TARGET"
    assert t["exit_price"] == 96.5


def test_time_exit_t2_close():
    df = _scalp_df()
    # 所有 high 都低于目标 → T+2（day7）收盘退出
    for i in range(5, 10):
        df.loc[i, "high"] = 94.5
    sig = ss.find_intraday_signals(df, low_win=5, low_band=0.03, trigger_th=-3.0)
    trades = ss.simulate_scalp(df, sig, trigger_th=-3.0, target_pct=3.0, cost_pct=0.0)
    t = trades[0]
    assert t["exit_reason"] == "TIME"
    assert t["exit_price"] == df["close"].iloc[7]  # day7 close = 96.0


def test_stop_variant():
    df = _scalp_df()
    df.loc[6, "low"] = 88.0  # T+1 下探破止损 93.12×0.96 = 89.40
    sig = ss.find_intraday_signals(df, low_win=5, low_band=0.03, trigger_th=-3.0)
    trades = ss.simulate_scalp(df, sig, trigger_th=-3.0, target_pct=3.0, stop_pct=4.0, cost_pct=0.0)
    t = trades[0]
    assert t["exit_reason"] == "STOP"
    assert t["exit_price"] == round(96 * 0.97 * 0.96, 2)


def test_t1_rule_same_day_no_exit():
    df = _scalp_df()
    df.loc[5, "high"] = 96.2  # 信号日 V 型反转 high ≥ 目标 95.91，但 T+1 规则当日不可卖
    for i in (6, 7):
        df.loc[i, "high"] = 94.5  # T+1/T+2 未过目标
    sig = ss.find_intraday_signals(df, low_win=5, low_band=0.03, trigger_th=-3.0)
    trades = ss.simulate_scalp(df, sig, trigger_th=-3.0, target_pct=3.0, cost_pct=0.0)
    t = trades[0]
    assert t["exit_reason"] == "TIME"  # 当日 V 转不能卖，持有到 T+2 收盘退出
    assert t["exit_price"] == df["close"].iloc[7]
    assert t["hold_days"] == 2


def test_overlap_skipped():
    df = _scalp_df()
    # day7 也触发（前收 95 → low 91.3 = -3.9%）
    df.loc[7, "low"] = 91.3
    sig = ss.find_intraday_signals(df, low_win=5, low_band=0.03, trigger_th=-3.0)
    assert sig.iloc[5] and sig.iloc[7]
    trades = ss.simulate_scalp(df, sig, trigger_th=-3.0, target_pct=3.0, cost_pct=0.0)
    # day5 持仓覆盖 day6-7 → day7 信号跳过
    assert len(trades) == 1


def test_cost_applied():
    df = _scalp_df()
    sig = ss.find_intraday_signals(df, low_win=5, low_band=0.03, trigger_th=-3.0)
    free = ss.simulate_scalp(df, sig, trigger_th=-3.0, target_pct=3.0, cost_pct=0.0)
    paid = ss.simulate_scalp(df, sig, trigger_th=-3.0, target_pct=3.0, cost_pct=0.1)
    assert paid[0]["ret_pct"] == pytest.approx(free[0]["ret_pct"] - 0.1, abs=1e-6)
