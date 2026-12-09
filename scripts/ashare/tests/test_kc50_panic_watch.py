"""kc50_panic_watch 观察哨测试（TDD 先行）。

观察哨规则（仅报告，不产生交易建议）：
- TRIGGERED：今日触发完整信号（120日低位±5% + 盘中low ≤ 前收×0.97 + 量比≥1.2）
- NEAR：低位条件满足且今日盘中 low ≤ 前收×0.985（-1.5%，接近触发）
- QUIET：其余
- 附：距上次触发的交易日数、当前量比、距120日低点距离
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import kc50_panic_watch as kw


def _bars(closes, lows=None, vols=None, opens=None, highs=None):
    n = len(closes)
    lows = lows or [c * 0.99 for c in closes]
    vols = vols or [1000.0] * n
    opens = opens or closes
    highs = highs or [c * 1.01 for c in closes]
    return pd.DataFrame(
        {
            "date": pd.date_range("2026-01-01", periods=n, freq="D"),
            "open": opens,
            "close": closes,
            "high": highs,
            "low": lows,
            "volume": vols,
        }
    )


def _base_closes(n=130, start=100.0, step=-0.1):
    # 缓慢阴跌到低位：close_n 接近前 120 日最低
    return [start + i * step for i in range(n)]


def test_triggered_state():
    closes = _base_closes(130)
    lows = [c * 0.99 for c in closes]
    vols = [1000.0] * 130
    # 末日：前收 97.1，盘中 low 93.6（-3.6% 触发），量比 1.6
    lows[-1] = closes[-2] * 0.964
    vols[-1] = 1600.0
    df = _bars(closes, lows=lows, vols=vols)
    st = kw.evaluate(df)
    assert st["state"] == "TRIGGERED"


def test_near_state():
    closes = _base_closes(130)
    lows = [c * 0.99 for c in closes]
    # 末日盘中 low = 前收×0.98（-2%，接近但未达 -3%）
    lows[-1] = closes[-2] * 0.98
    df = _bars(closes, lows=lows)
    st = kw.evaluate(df)
    assert st["state"] == "NEAR"
    assert st["low_position_ok"] is True


def test_quiet_when_not_low_position():
    # 收盘缓慢上行，远离 120 日低点 → QUIET
    closes = [100.0 + i * 0.2 for i in range(130)]
    df = _bars(closes)
    st = kw.evaluate(df)
    assert st["state"] == "QUIET"
    assert st["low_position_ok"] is False


def test_days_since_trigger():
    closes = _base_closes(130)
    lows = [c * 0.99 for c in closes]
    vols = [1000.0] * 130
    # 5 天前触发过一次：low=前收×0.965，量比 1.5
    lows[-6] = closes[-7] * 0.965
    vols[-6] = 1500.0
    df = _bars(closes, lows=lows, vols=vols)
    st = kw.evaluate(df)
    assert st["days_since_trigger"] == 5


def test_volume_ratio_reported():
    closes = _base_closes(130)
    vols = [1000.0] * 130
    vols[-1] = 1300.0
    df = _bars(closes, vols=vols)
    st = kw.evaluate(df)
    assert st["vol_ratio"] > 1.2  # 末日量比约 1.3
    assert "dist_to_low_pct" in st


def test_amount_column_alias():
    # 链路缓存列名是 volume；也兼容 amount 列
    closes = _base_closes(130)
    df = _bars(closes).rename(columns={"volume": "amount"})
    st = kw.evaluate(df)
    assert st["state"] in ("TRIGGERED", "NEAR", "QUIET")
