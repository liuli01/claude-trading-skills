"""FTD 跟进日状态机测试（欧奈尔/IBD 规则，A股分指数阈值）。

状态路径：NO_SIGNAL → CORRECTION → RALLY_ATTEMPT(d1-3) → FTD_WINDOW(d4-10)
  → FTD_CONFIRMED → UPTREND_RESUMED（创新高）
  失败分支：RALLY_FAILED（跌破参考低点/第11天无FTD）、FTD_INVALIDATED、深度回撤重回 CORRECTION
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ftd_tracker as ft


def _bars_from_closes(spec):
    """spec: list of (close, vol) 或 (close, vol, low) 或 (close, vol, low, high)。"""
    rows = []
    for i, s in enumerate(spec):
        close, vol = s[0], s[1]
        low = s[2] if len(s) > 2 else close * 0.995
        high = s[3] if len(s) > 3 else close * 1.005
        rows.append(
            {
                "date": f"2026-02-{i + 1:02d}",
                "open": close,
                "close": close,
                "high": high,
                "low": low,
                "volume": vol,
            }
        )
    return pd.DataFrame(rows)


def _correction_then_rally(ftd_gain=1.0, ftd_day=5, ftd_vol_boost=True):
    """构造：上涨到 110 → 回调到 105（-4.5%，≥3个下跌收盘）→ 第 ftd_day 天 FTD。"""
    spec = [(100, 1000), (103, 1100), (106, 1100), (110, 1200)]  # 峰值 110
    spec += [(108, 1300), (106.5, 1200), (105, 1100)]  # 3 连阴 → 回调确认
    spec.append((104.8, 900))  # Day1 前一日（再创新低收盘）
    spec.append((105.2, 950))  # Day1：上涨收盘
    # Day2.. 走到 ftd_day 前一天
    day = 2
    while day < ftd_day:
        spec.append((spec[-1][0] * 1.001, 950))
        day += 1
    # FTD 当日：涨幅 ftd_gain + 0.2pp，量按需放大
    prev_close = spec[-1][0]
    vol = 2000 if ftd_vol_boost else 900
    spec.append((prev_close * (1 + (ftd_gain + 0.2) / 100), vol))
    return _bars_from_closes(spec)


class TestNoSignalAndCorrection:
    def test_no_correction_no_signal(self):
        bars = _bars_from_closes([(100 + i, 1000) for i in range(10)])  # 一路上涨
        r = ft.track_ftd(bars, ftd_gain_pct=1.0)
        assert r["state"] == "NO_SIGNAL"

    def test_correction_qualified(self):
        spec = [(100, 1000), (105, 1000), (103.5, 1100), (102, 1100), (100.5, 1100)]
        bars = _bars_from_closes(spec)  # 收盘较峰值 105 回撤 >3%，3 连阴
        r = ft.track_ftd(bars, ftd_gain_pct=1.0)
        assert r["state"] in ("CORRECTION", "RALLY_ATTEMPT")  # 末根是阴线，无 Day1 → CORRECTION
        assert r["state"] == "CORRECTION"

    def test_shallow_decline_not_correction(self):
        spec = [(100, 1000), (101, 1000), (100.5, 1100), (100, 1100), (99.5, 1100)]
        bars = _bars_from_closes(spec)  # 仅 -1.5%，不够 3%
        r = ft.track_ftd(bars, ftd_gain_pct=1.0)
        assert r["state"] == "NO_SIGNAL"


class TestRallyAttempt:
    def test_day1_on_up_close(self):
        spec = [(100, 1000), (105, 1000), (103, 1100), (101.5, 1100), (100, 1100), (100.5, 900)]
        bars = _bars_from_closes(spec)
        r = ft.track_ftd(bars, ftd_gain_pct=1.0)
        assert r["state"] == "RALLY_ATTEMPT"
        assert r["rally_day"] == 1

    def test_day1_on_upper_half_close_even_if_down(self):
        # 阴线但收盘在当日振幅上半区 → 也算 Day1
        spec = [(100, 1000), (105, 1000), (103, 1100), (101.5, 1100), (100, 1100)]
        spec.append((99.8, 900, 98.0, 101.0))  # close=99.8 ≥ (101.0+98.0)/2=99.5
        bars = _bars_from_closes(spec)
        r = ft.track_ftd(bars, ftd_gain_pct=1.0)
        assert r["state"] == "RALLY_ATTEMPT"
        assert r["rally_day"] == 1


class TestFTDWindow:
    def test_ftd_on_day5_with_gain_and_volume(self):
        bars = _correction_then_rally(ftd_gain=1.0, ftd_day=5)
        r = ft.track_ftd(bars, ftd_gain_pct=1.0)
        assert r["state"] == "FTD_CONFIRMED"
        assert r["rally_day"] == 5
        assert r["ftd_date"] is not None

    def test_no_ftd_without_volume(self):
        bars = _correction_then_rally(ftd_gain=1.0, ftd_day=5, ftd_vol_boost=False)
        r = ft.track_ftd(bars, ftd_gain_pct=1.0)
        assert r["state"] != "FTD_CONFIRMED"

    def test_per_index_threshold(self):
        # 涨幅 1.2%：上证(阈值1.0)触发，创业板(阈值1.5)不触发
        bars = _correction_then_rally(ftd_gain=1.0, ftd_day=5)  # 实际涨幅 1.2%
        assert ft.track_ftd(bars, ftd_gain_pct=1.0)["state"] == "FTD_CONFIRMED"
        assert ft.track_ftd(bars, ftd_gain_pct=1.5)["state"] != "FTD_CONFIRMED"

    def test_big_gain_before_day4_is_not_ftd(self):
        bars = _correction_then_rally(ftd_gain=1.0, ftd_day=3)  # Day3 大涨不算
        r = ft.track_ftd(bars, ftd_gain_pct=1.0)
        assert r["state"] == "RALLY_ATTEMPT"
        assert r["rally_day"] == 3

    def test_ftd_on_day10_boundary(self):
        bars = _correction_then_rally(ftd_gain=1.0, ftd_day=10)
        r = ft.track_ftd(bars, ftd_gain_pct=1.0)
        assert r["state"] == "FTD_CONFIRMED"
        assert r["rally_day"] == 10

    def test_no_ftd_by_day10_rally_failed(self):
        bars = _correction_then_rally(ftd_gain=1.0, ftd_day=11)  # Day11 才大涨 → 过期
        r = ft.track_ftd(bars, ftd_gain_pct=1.0)
        assert r["state"] in ("RALLY_FAILED", "RALLY_ATTEMPT")  # 失败后该大涨日可重新武装为 Day1
        assert r["state"] == "RALLY_FAILED" or r["rally_day"] == 1


class TestRallyFailure:
    def test_undercut_reference_low_fails(self):
        spec = [(100, 1000), (105, 1000), (103, 1100), (101.5, 1100), (100, 1100)]
        spec.append((100.5, 900))  # Day1，参考低点 = min low ≈ 99.5
        spec.append((100.8, 900))
        spec.append((100.2, 900, 99.0))  # low 99.0 < 99.5 → 反弹失败
        bars = _bars_from_closes(spec)
        r = ft.track_ftd(bars, ftd_gain_pct=1.0)
        assert r["state"] == "RALLY_FAILED"

    def test_equal_low_holds(self):
        spec = [(100, 1000), (105, 1000), (103, 1100), (101.5, 1100), (100, 1100, 99.5)]
        spec.append((100.5, 900, 99.5))  # Day1，参考低点 99.5
        spec.append((100.8, 900, 99.5))  # low 恰好 = 参考低点 → 不算跌破
        bars = _bars_from_closes(spec)
        r = ft.track_ftd(bars, ftd_gain_pct=1.0)
        assert r["state"] == "RALLY_ATTEMPT"


class TestPostFTD:
    def test_new_high_resumes_uptrend(self):
        spec = [(100, 1000), (103, 1100), (106, 1100), (110, 1200)]
        spec += [(108, 1300), (106.5, 1200), (105, 1100)]
        spec.append((105.2, 950))  # Day1
        spec += [(105.4, 950), (105.6, 950), (105.8, 950)]  # Day2-4
        spec.append((107.0, 2000))  # Day5 FTD（+1.13% 放量）
        spec.append((111.0, 1500))  # 收盘 > 回调前峰值 110 → 创新高
        bars = _bars_from_closes(spec)
        r = ft.track_ftd(bars, ftd_gain_pct=1.0)
        assert r["state"] == "UPTREND_RESUMED"

    def test_break_rally_low_invalidates(self):
        spec = [(100, 1000), (103, 1100), (106, 1100), (110, 1200)]
        spec += [(108, 1300), (106.5, 1200), (105, 1100, 104.5)]  # 参考低点将含 104.5
        spec.append((105.2, 950, 104.5))  # Day1
        spec += [(105.4, 950), (105.6, 950), (105.8, 950)]
        spec.append((107.0, 2000))  # FTD
        spec.append((105.0, 1500, 104.0))  # low 104.0 < 104.5 → 失效
        bars = _bars_from_closes(spec)
        r = ft.track_ftd(bars, ftd_gain_pct=1.0)
        assert r["state"] in ("FTD_INVALIDATED", "RALLY_ATTEMPT", "RALLY_FAILED", "CORRECTION")
        assert r["state"] == "FTD_INVALIDATED"

    def test_10pct_drawdown_reenters_correction(self):
        # 深下影构造使参考低点 96.0 远离后续回撤路径，隔离"跌破低点失效"分支
        spec = [(100, 1000, 99.5), (103, 1100, 102.5), (106, 1100, 105.5), (110, 1200, 109.5)]
        spec += [(108, 1300, 100.0), (106.5, 1200, 97.0), (105, 1100, 96.0)]
        spec.append((105.2, 950, 96.0))  # Day1，参考低点 96.0
        spec += [(105.4, 950, 104.9), (105.6, 950, 105.1), (105.8, 950, 105.3)]
        spec.append((107.0, 2000, 106.5))  # FTD
        spec.append((108.0, 1200, 107.5))  # post-FTD 峰值 108
        spec.append((100.0, 1300, 99.5))  # -7.4%，low 99.5 > 96 不失效
        spec.append((97.0, 1300, 96.5))  # 距 108 峰值 -10.2% → 重回回调
        bars = _bars_from_closes(spec)
        r = ft.track_ftd(bars, ftd_gain_pct=1.0)
        assert r["state"] in ("CORRECTION", "RALLY_ATTEMPT", "RALLY_FAILED")
        assert r["state"] == "CORRECTION"
