"""衰竭锤子信号测试（移植 stockbee-exhaustion-hammer-screener）。"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import exhaustion_hammer as eh


def _bars(spec):
    rows = []
    for i, s in enumerate(spec):
        o, c, h, lo, v = s
        rows.append(
            {
                "date": f"2026-06-{i + 1:02d}",
                "open": o,
                "close": c,
                "high": h,
                "low": lo,
                "volume_lots": v,
                "amount": None,
            }
        )
    return pd.DataFrame(rows)


def _base_with_high():
    """前 45 日：第 30 日高点 120，随后回落到 100 附近（回撤 16.7%，在 6-35% 区间）。"""
    spec = [(100, 100, 100.5, 99.5, 60000)] * 29
    spec.append((100, 118, 120.0, 99.5, 150000))  # 近期高点 120
    spec += [(118, 112, 118.5, 111.5, 80000)] * 5  # 回落
    spec += [(112, 105, 112.5, 104.5, 60000)] * 5  # 继续回落
    spec += [(105, 100.5, 105.5, 100.0, 60000)] * 5  # 跌至 100 附近，前5日最低 ~100.0
    return spec


def _hammer_bar(open_=99.0, close=101.0, high=101.5, low=95.0, vol=60000):
    """标准锤子：下穿前5日低点(100.0)回收其上；下影 (99-95)=4 ≥40%振幅(6.5)；
    上影 0.5/6.5=7.7% ≤35%；下影/实体 4/2=2.0 ≥1.5；收盘位置 (101-95)/6.5=92%。"""
    return (open_, close, high, low, vol)


class TestHammerValid:
    def test_valid_hammer(self):
        spec = _base_with_high() + [_hammer_bar()]
        r = eh.evaluate_hammer(_bars(spec))
        assert r is not None
        assert r["signal"] == "exhaustion_hammer"
        assert 6.0 <= r["pullback_pct"] <= 35.0
        assert r["grade"] in ("A", "B", "C")


class TestPullbacks:
    def test_pullback_too_shallow_fails(self):
        # 高点 120 → 收 115（回撤仅 4.2% < 6%）
        spec = _base_with_high()[:36] + [(112, 115, 115.5, 111.5, 60000)] * 9
        spec += [(114, 115.2, 116.0, 110.0, 60000)]  # 锤子形态但回撤不够
        assert eh.evaluate_hammer(_bars(spec)) is None

    def test_pullback_too_deep_fails(self):
        # 高点 120 → 收 77（回撤 35.8% > 35%），几何/回收均合规，仅回撤超标
        spec = _base_with_high()[:36] + [(112, 74, 112.5, 73.5, 60000)] * 9
        spec += [(76.5, 77.0, 77.5, 72.0, 60000)]
        assert eh.evaluate_hammer(_bars(spec)) is None


class TestGeometry:
    def test_no_undercut_fails(self):
        # 低点 100.5 未跌破前5日最低点（100.0）→ 非下穿
        spec = _base_with_high() + [_hammer_bar(low=100.5, open_=100.8, close=101.5, high=102.0)]
        assert eh.evaluate_hammer(_bars(spec)) is None

    def test_no_reclaim_fails(self):
        # 下穿但收盘 99.0 未收回前5日低点（100.0）之上
        spec = _base_with_high() + [_hammer_bar(open_=99.5, close=99.0)]
        assert eh.evaluate_hammer(_bars(spec)) is None

    def test_upper_wick_too_big_fails(self):
        # high 提到 104：上影 3/9 = 33%... 调 high 到 106 → 上影 5/11=45% >35%
        spec = _base_with_high() + [_hammer_bar(high=106.0)]
        assert eh.evaluate_hammer(_bars(spec)) is None

    def test_wick_too_small_fails(self):
        # low 98.0：下影 (99-98)=1.0/3.0=33.3% <40%
        spec = _base_with_high() + [_hammer_bar(low=98.0, high=101.0, close=100.5, open_=99.0)]
        assert eh.evaluate_hammer(_bars(spec)) is None

    def test_close_location_too_low_fails(self):
        # 收在下半区：open 100, close 96.5, high 101, low 95 → 位置 (96.5-95)/6=25%
        spec = _base_with_high() + [(100.0, 96.5, 101.0, 95.0, 60000)]
        assert eh.evaluate_hammer(_bars(spec)) is None


class TestVolume:
    def test_climactic_volume_fails(self):
        # 量比 > 2.0（高潮放量非衰竭）
        spec = _base_with_high() + [_hammer_bar(vol=200000)]
        assert eh.evaluate_hammer(_bars(spec)) is None

    def test_drying_volume_bonus(self):
        # 缩量（vol 40000，量比 ≈0.58 ∈ [0.5,2.0]）→ 通过且含缩量加分
        spec = _base_with_high() + [_hammer_bar(vol=40000)]
        r = eh.evaluate_hammer(_bars(spec))
        assert r is not None
        assert r["volume_ratio"] < 1.0
