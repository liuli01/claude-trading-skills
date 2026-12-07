"""下跌时长分析测试（移植 downtrend-duration-analyzer 核心算法）。"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import analyze_downtrends as ad


def _bars(closes):
    return pd.DataFrame(
        {
            "date": [f"2026-{i % 12 + 1:02d}-{(i % 28) + 1:02d}" for i in range(len(closes))],
            "close": closes,
        }
    )


def _decline_fixture(depth_per_day=2.0, days=10, prefix=95.0, peak=100.0):
    """构造内部含单峰单谷的序列：4 平 + 峰 + 跌 days 天 + 回升。"""
    trough = peak - depth_per_day * days
    closes = [prefix] * 4 + [peak]
    closes += [peak - depth_per_day * i for i in range(1, days + 1)]
    closes += [trough + depth_per_day * i for i in range(1, days + 1)]
    return closes  # 峰 idx=4，谷 idx=4+days


class TestPeaksTroughs:
    def test_single_peak_trough(self):
        closes = _decline_fixture(2.5, 8)
        peaks, troughs = ad.detect_peaks_troughs(_bars(closes), peak_window=3)
        assert peaks == [4]
        # 平台前缀 idx=3 也是窗口最小值 → 附带标记；深度过滤在 find_downtrends 里剔除
        assert troughs == [3, 12]

    def test_flat_series_no_downtrend(self):
        bars = _bars([100.0] * 20)
        peaks, troughs = ad.detect_peaks_troughs(bars, peak_window=3)
        dts = ad.find_downtrends(bars, peaks, troughs)
        assert dts == []


class TestFindDowntrends:
    def test_downtrend_detected_with_depth_duration(self):
        closes = _decline_fixture(2.0, 10)
        bars = _bars(closes)
        peaks, troughs = ad.detect_peaks_troughs(bars, peak_window=3)
        dts = ad.find_downtrends(bars, peaks, troughs, min_depth_pct=5.0, min_duration_days=3)
        assert len(dts) == 1
        assert dts[0]["duration_days"] == 10
        assert dts[0]["depth_pct"] == -20.0

    def test_shallow_decline_filtered(self):
        closes = _decline_fixture(0.4, 10)  # 仅 -4%，不足 5%
        bars = _bars(closes)
        peaks, troughs = ad.detect_peaks_troughs(bars, peak_window=3)
        assert ad.find_downtrends(bars, peaks, troughs, min_depth_pct=5.0) == []

    def test_short_decline_filtered(self):
        closes = [100, 92, 100, 92, 100, 92, 100, 92, 100]  # 锯齿，峰谷仅隔1天
        bars = _bars(closes)
        peaks, troughs = ad.detect_peaks_troughs(bars, peak_window=1)
        dts = ad.find_downtrends(bars, peaks, troughs, min_depth_pct=5.0, min_duration_days=3)
        assert dts == []


class TestStatistics:
    def test_compute_statistics(self):
        dts = [
            {"duration_days": 5, "depth_pct": -6},
            {"duration_days": 10, "depth_pct": -8},
            {"duration_days": 20, "depth_pct": -12},
        ]
        stats = ad.compute_statistics(dts)
        assert stats["total_downtrends"] == 3
        assert stats["median_duration_days"] == 10
        assert stats["mean_duration_days"] == round((5 + 10 + 20) / 3, 1)

    def test_empty_statistics(self):
        assert ad.compute_statistics([])["total_downtrends"] == 0

    def test_market_cap_tiers(self):
        assert ad.market_cap_tier(30.0) == "small"  # <50亿
        assert ad.market_cap_tier(100.0) == "mid"  # 50-200亿
        assert ad.market_cap_tier(500.0) == "large"  # ≥200亿
        assert ad.market_cap_tier(None) == "unknown"
