"""动量爆发信号测试（移植 stockbee-momentum-burst-screener，A股换算）。"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import momentum_burst as mb


def _bars(spec):
    """spec: (open, close, high, low, vol, amount|None)。"""
    rows = []
    for i, s in enumerate(spec):
        o, c, h, lo, v = s[0], s[1], s[2], s[3], s[4]
        rows.append(
            {
                "date": f"2026-05-{i + 1:02d}",
                "open": o,
                "close": c,
                "high": h,
                "low": lo,
                "volume_lots": v,
                "amount": s[5] if len(s) > 5 else None,
            }
        )
    return pd.DataFrame(rows)


def _base_bars():
    """前 5 日窄幅平盘（基准），供叠加触发日。"""
    return [(100, 100, 100.5, 99.5, 60000, 6e7)] * 5


def _quiet_base(n=20, vol=50000):
    """n 日平盘，量能 vol，供量能相对 20 日均量的测试。"""
    return [(100, 100, 100.5, 99.5, vol, 6e7)] * n


class TestBoardAwareThreshold:
    def test_main_board_4pct_not_enough(self):
        # 主板 +5%：低于 7% 分档阈值，不应触发 4pct_breakout
        spec = _quiet_base() + [(100, 105, 105.5, 99.5, 200000, 1.5e8)]
        r = mb.evaluate_burst(_bars(spec), code="600001")
        assert r is None or "4pct_breakout" not in r["triggers"]

    def test_main_board_7pct_triggers(self):
        spec = _quiet_base() + [(100, 107, 107.5, 99.5, 200000, 1.5e8)]
        r = mb.evaluate_burst(_bars(spec), code="600001")
        assert r is not None
        assert "4pct_breakout" in r["triggers"]

    def test_gem_10pct_threshold(self):
        # 创业板 +9%：低于 10% 分档阈值，不应触发 4pct_breakout
        spec = _quiet_base() + [(100, 109, 109.5, 99.5, 200000, 1.5e8)]
        r = mb.evaluate_burst(_bars(spec), code="300001")
        assert r is None or "4pct_breakout" not in r["triggers"]

    def test_gem_11pct_triggers(self):
        spec = _quiet_base() + [(100, 111, 112.0, 102.0, 200000, 1.5e8)]
        r = mb.evaluate_burst(_bars(spec), code="300001")
        assert r is not None
        assert "4pct_breakout" in r["triggers"]

    def test_no_code_defaults_main_7pct(self):
        # 不传 code → 主板口径：+5% 不触发，+7% 触发
        spec5 = _quiet_base() + [(100, 105, 105.5, 99.5, 200000, 1.5e8)]
        assert mb.evaluate_burst(_bars(spec5)) is None or "4pct_breakout" not in mb.evaluate_burst(_bars(spec5))["triggers"]


class TestVolume20d:
    def test_volume_expansion_uses_20d_avg(self):
        # 20 日低量 10000，触发日 50000 手 = 5×20日均量 → 量能爆发
        spec = _quiet_base(n=20, vol=10000) + [(100, 107, 107.5, 99.5, 50000, 1.5e8)]
        r = mb.evaluate_burst(_bars(spec), code="600001")
        assert r is not None
        assert "4pct_breakout" in r["triggers"]

    def test_volume_below_2x_avg_blocks(self):
        # 20 日高量 100000，触发日 150000 = 1.5×均值 → 不足 2×，不触发 4pct_breakout
        spec = _quiet_base(n=20, vol=100000) + [(100, 107, 107.5, 99.5, 150000, 1.5e8)]
        r = mb.evaluate_burst(_bars(spec), code="600001")
        assert r is None or "4pct_breakout" not in r["triggers"]


class TestLimitUpSemantics:
    def test_limit_up_close_trigger(self):
        # 主板涨停封板收盘（+10%，收最高价）→ limit_up_close 触发
        prev_close = 100.0
        limit_price = round(prev_close * 1.10, 2)
        spec = _quiet_base() + [(100, limit_price, limit_price, 99.5, 300000, 1.5e8)]
        r = mb.evaluate_burst(_bars(spec), code="600001")
        assert r is not None
        assert "limit_up_close" in r["triggers"]

    def test_limit_up_requires_close_at_limit(self):
        # 盘中摸到涨停但收盘回落 +5% → 不应有 limit_up_close（炸板）
        spec = _quiet_base() + [(100, 105, 110, 99.5, 300000, 1.5e8)]  # high 触及涨停价
        r = mb.evaluate_burst(_bars(spec), code="600001")
        assert r is None or "limit_up_close" not in r["triggers"]


class TestTriggers:
    def test_4pct_breakout(self):
        # 主板 +7% 放量 → 触发 4pct_breakout（板块分档阈值）
        spec = _base_bars() + [(100, 107, 107.5, 99.5, 120000, 1.5e8)]
        r = mb.evaluate_burst(_bars(spec))
        assert r is not None
        assert "4pct_breakout" in r["triggers"]
        assert r["primary"] == "4pct_breakout"
        assert r["day_gain_pct"] == 7.0

    def test_4pct_requires_volume_expansion(self):
        # +7% 但量能仅 1.5×20日均量（<2×）→ 不触发 4pct_breakout
        spec = _quiet_base(n=20, vol=100000) + [(100, 107, 107.5, 99.5, 150000, 6e7)]
        r = mb.evaluate_burst(_bars(spec))
        assert r is None or "4pct_breakout" not in r["triggers"]

    def test_body_breakout(self):
        # 涨幅仅 +2%，但实体 (105-101)/101 ≈ 3.96% → body 触发
        spec = _base_bars() + [(101, 105, 105.5, 100.5, 120000, 1.5e8)]
        r = mb.evaluate_burst(_bars(spec))
        assert "body_breakout" in r["triggers"]

    def test_range_expansion(self):
        # 当日振幅 4 > 前3日最大振幅 1；前日涨幅 0 ≤ 2%；放量
        spec = _base_bars() + [(99, 102, 104, 100, 120000, 1.5e8)]
        r = mb.evaluate_burst(_bars(spec))
        assert "range_expansion" in r["triggers"]

    def test_range_expansion_blocked_by_hot_prev_day(self):
        # 前一日已涨 +4%（>2%）→ 不算收缩后的区间扩张
        spec = _base_bars() + [
            (100, 104, 104.5, 99.5, 60000, 6e7),
            (104, 106, 108, 103, 120000, 1.5e8),
        ]
        r = mb.evaluate_burst(_bars(spec))
        assert r is None or "range_expansion" not in r["triggers"]

    def test_big_turnover_tag(self):
        spec = _base_bars() + [(100, 105, 105.5, 99.5, 120000, 1.5e8)]  # 成交1.5亿
        assert "big_turnover" in mb.evaluate_burst(_bars(spec))["triggers"]

    def test_big_turnover_skipped_when_amount_missing(self):
        spec = _base_bars() + [(100, 107, 107.5, 99.5, 120000)]  # 无成交额列，+7%
        r = mb.evaluate_burst(_bars(spec))
        assert "big_turnover" not in r["triggers"]
        assert "4pct_breakout" in r["triggers"]  # 其余逻辑不受影响

    def test_volume_floor_blocks_all(self):
        spec = _base_bars() + [(100, 105, 105.5, 99.5, 10000, 6e7)]  # 量<5万手且成交额<1亿
        assert mb.evaluate_burst(_bars(spec)) is None


class TestFailureFilters:
    def test_recent_breakdown_rejects(self):
        # 前 5 日内有 -4.5% 崩溃日 → 否决
        spec = [
            (100, 100, 100.5, 99.5, 60000, 6e7),
            (100, 95.5, 100.5, 95.0, 60000, 6e7),  # -4.5% 崩溃
            (95.5, 96, 96.5, 95.0, 60000, 6e7),
            (96, 97, 97.5, 95.5, 60000, 6e7),
            (97, 98, 98.5, 96.5, 60000, 6e7),
            (98, 103, 103.5, 97.5, 120000, 1.5e8),
        ]  # +5.1% 放量
        r = mb.evaluate_burst(_bars(spec))
        assert r is None

    def test_weak_close_location_rejects(self):
        # 前收 96，收 100.8 涨 +5% 触发4%标签；但收在振幅下 1/3（位置 21.7%）→ 否决
        spec = [(96, 96, 96.5, 95.5, 60000, 6e7)] * 5 + [(104, 100.8, 105.5, 99.5, 120000, 1.5e8)]
        r = mb.evaluate_burst(_bars(spec))
        assert r is None

    def test_risk_too_wide_rejects(self):
        # 收 105 低 93 → 止损距离 11.4% > 10%
        spec = _base_bars() + [(100, 105, 105.5, 93.0, 120000, 1.5e8)]
        r = mb.evaluate_burst(_bars(spec))
        assert r is None


class TestScoring:
    def test_grade_bands(self):
        # range(10)+body(8)+成交(2)+收盘位置88.9%(10)+止损距离3.83%(12) → 42分 A
        spec = _base_bars() + [(101, 104.5, 105.0, 100.5, 120000, 1.5e8)]
        r = mb.evaluate_burst(_bars(spec))
        assert r["grade"] == "A"
        assert r["score"] >= 30

    def test_stop_reference_is_day_low(self):
        spec = _base_bars() + [(100, 105, 105.5, 99.0, 120000, 1.5e8)]
        r = mb.evaluate_burst(_bars(spec))
        assert r["stop"] == 99.0
        assert r["risk_pct_to_stop"] == round((105 - 99) / 105 * 100, 2)

