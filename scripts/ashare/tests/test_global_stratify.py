"""外盘分层过滤验证测试（TDD red）。"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
for _p in (
    REPO_ROOT / "scripts" / "ashare" / "backtest",
    REPO_ROOT / "skills" / "ashare-global-signal" / "scripts",
):
    sys.path.insert(0, str(_p))

import global_math as gm  # noqa: E402
import global_replay as gr  # noqa: E402
import global_stratify as gst  # noqa: E402


def _bars(dates, closes) -> pd.DataFrame:
    return pd.DataFrame({"date": pd.to_datetime(dates), "close": closes})


# ── global_replay：日期对齐无前视偏差 ─────────────────────────

def test_us_alignment_no_lookahead():
    """A股交易日 t：美股只能用 date < t 的收盘（t 日晚美股才开盘）。"""
    bars = {
        "DJI": _bars(["2026-12-03", "2026-12-04", "2026-12-07"], [99.0, 100.0, 101.0]),
        "SPX": _bars(["2026-12-03", "2026-12-04", "2026-12-07"], [99.0, 100.0, 101.0]),
        "IXIC": _bars(["2026-12-03", "2026-12-04", "2026-12-07"], [99.0, 100.0, 101.0]),
    }
    day = pd.Timestamp("2026-12-07")
    rows = gr.us_rows_for(day, bars)
    # 12-07 美股尚未收盘 → 用 12-04 收盘 100.0，prev 99.0
    for r in rows:
        assert r["pct"] == pytest.approx(gm.pct_change(99.0, 100.0))
    # 次日 12-08：12-07 美股收盘（北京 12-08 凌晨）才可用
    rows_next = gr.us_rows_for(pd.Timestamp("2026-12-08"), bars)
    for r in rows_next:
        assert r["pct"] == pytest.approx(gm.pct_change(100.0, 101.0))


def test_asia_same_day_close():
    """亚太指数用同日收盘（首尔 14:30 / 日经 13:00 / 台湾 13:30 CST 均早于 A股 15:10）。"""
    bars = {
        "NKY": _bars(["2026-12-04", "2026-12-07"], [100.0, 102.0]),
        "KOSPI": _bars(["2026-12-04", "2026-12-07"], [50.0, 49.0]),
        "TWJQ": _bars(["2026-12-04", "2026-12-07"], [30.0, 30.0]),
    }
    rows = gr.asia_rows_for(pd.Timestamp("2026-12-07"), bars)
    by_name = {r["name"]: r["pct"] for r in rows}
    assert by_name["日经225"] == pytest.approx(gm.pct_change(100.0, 102.0))
    assert by_name["首尔综合"] == pytest.approx(gm.pct_change(50.0, 49.0))
    assert by_name["台湾加权"] == pytest.approx(0.0)


def test_asia_holiday_skipped():
    """某亚太指数当日无数据（休市）→ 跳过该指数，等同实盘缺失处理。"""
    bars = {
        "NKY": _bars(["2026-12-04", "2026-12-07"], [100.0, 102.0]),
        "KOSPI": _bars(["2026-12-04"], [50.0]),  # 12-07 无数据
        "TWJQ": _bars(["2026-12-04", "2026-12-07"], [30.0, 30.0]),
    }
    rows = gr.asia_rows_for(pd.Timestamp("2026-12-07"), bars)
    names = {r["name"] for r in rows}
    assert "首尔综合" not in names
    assert len(rows) == 2


def test_replay_uses_global_math_risk_on():
    """全线上涨 → 合成 RISK_ON；调用实盘同款 global_math 函数。"""
    days = pd.DatetimeIndex([pd.Timestamp("2026-12-07")])
    bars = {
        "DJI": _bars(["2026-12-04"], [100.0]),
        "SPX": _bars(["2026-12-04"], [101.0]),
        "IXIC": _bars(["2026-12-04"], [102.0]),
    }
    # 美股仅一根 → 无法算隔夜涨跌（len<2），us_rows 为空 → NEUTRAL
    df = gr.replay_global_signals(days, bars)
    assert df.iloc[0]["us_signal"] == "NEUTRAL"

    us_full = {k: _bars(["2026-12-03", "2026-12-04"], [99.0, c])
               for k, c in [("DJI", 100.5), ("SPX", 100.6), ("IXIC", 101.2)]}
    asia_full = {k: _bars(["2026-12-04", "2026-12-07"], [100.0, c])
                 for k, c in [("NKY", 100.6), ("KOSPI", 100.8), ("TWJQ", 100.4)]}
    bars2 = {**us_full, **asia_full}
    df2 = gr.replay_global_signals(days, bars2)
    assert df2.iloc[0]["us_signal"] == "RISK_ON"
    assert df2.iloc[0]["asia_signal"] == "RISK_ON"
    assert df2.iloc[0]["syn_signal"] == "RISK_ON"


def test_replay_panic_dominates():
    """亚太任一大跌（≤-1.5%）→ PANIC → 合成 SELL_BIAS。"""
    days = pd.DatetimeIndex([pd.Timestamp("2026-12-07")])
    us_full = {k: _bars(["2026-12-03", "2026-12-04"], [99.0, 100.0])
               for k in ("DJI", "SPX", "IXIC")}
    asia = {
        "NKY": _bars(["2026-12-04", "2026-12-07"], [100.0, 97.5]),  # -2.5% → PANIC
        "KOSPI": _bars(["2026-12-04", "2026-12-07"], [100.0, 99.5]),
        "TWJQ": _bars(["2026-12-04", "2026-12-07"], [100.0, 99.8]),
    }
    df = gr.replay_global_signals(days, {**us_full, **asia})
    assert df.iloc[0]["asia_signal"] == "PANIC"
    assert df.iloc[0]["syn_signal"] == "SELL_BIAS"


# ── global_stratify：join + 分层聚合 + 过滤模拟 ──────────────

def _events_df() -> pd.DataFrame:
    rows = [
        {"source": "vcp", "signal_date": "2026-12-01", "excess20": 5.0},
        {"source": "vcp", "signal_date": "2026-12-01", "excess20": 3.0},
        {"source": "vcp", "signal_date": "2026-12-02", "excess20": -2.0},
        {"source": "vcp", "signal_date": "2026-12-02", "excess20": -1.0},
        {"source": "momentum", "signal_date": "2026-12-01", "excess20": 1.0},
        {"source": "momentum", "signal_date": "2026-12-02", "excess20": 0.0},
    ]
    df = pd.DataFrame(rows)
    # stratify/filter 会遍历全部 horizon，夹具需补齐其余列
    for h in (1, 5, 10):
        df[f"excess{h}"] = df["excess20"]
    return df


def _daily_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"date": "2026-12-01", "us_signal": "RISK_ON", "asia_signal": "RISK_ON", "syn_signal": "RISK_ON"},
            {"date": "2026-12-02", "us_signal": "RISK_OFF", "asia_signal": "PANIC", "syn_signal": "SELL_BIAS"},
        ]
    )


def test_attach_signals_join():
    merged = gst.attach_signals(_events_df(), _daily_df())
    by_date = dict(zip(pd.to_datetime(merged["signal_date"]).dt.strftime("%Y-%m-%d"), merged["syn_signal"]))
    assert by_date["2026-12-01"] == "RISK_ON"
    assert by_date["2026-12-02"] == "SELL_BIAS"
    assert len(merged) == len(_events_df())


def test_stratify_by_state():
    merged = gst.attach_signals(_events_df(), _daily_df())
    strat = gst.stratify_by_state(merged)
    vcp_risk_on = strat[("vcp", "RISK_ON")]["h20"]
    assert vcp_risk_on["n"] == 2
    assert vcp_risk_on["mean_excess"] == pytest.approx(4.0)
    vcp_sell = strat[("vcp", "SELL_BIAS")]["h20"]
    assert vcp_sell["n"] == 2
    assert vcp_sell["mean_excess"] == pytest.approx(-1.5)
    # 未出现的状态也应有键（n=0）
    assert strat[("vcp", "CAUTIOUS")]["h20"]["n"] == 0


def test_filter_simulation():
    merged = gst.attach_signals(_events_df(), _daily_df())
    sim = gst.filter_simulation(merged)
    vcp = sim["vcp"]
    assert vcp["all_n"] == 4
    assert vcp["kept_n"] == 2  # 仅 RISK_ON 日保留
    assert vcp["all_mean_excess20"] == pytest.approx((5.0 + 3.0 - 2.0 - 1.0) / 4)
    assert vcp["kept_mean_excess20"] == pytest.approx(4.0)
