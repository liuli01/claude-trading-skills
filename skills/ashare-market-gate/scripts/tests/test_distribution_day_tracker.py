"""派发日（Distribution Day）检测/过期/失效 测试。

规则（IBD/欧奈尔，A股适配）：
- 判定：收盘较前收跌 >= 0.2% 且当日成交量 > 前一日成交量
- 过期：第 25 个交易日后移除
- 提前失效：之后任一交易日最高价 >= DD收盘 × 1.05
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import distribution_day_tracker as ddt


def _bars(rows):
    """rows: list of (close, volume, high)；high 省略时等于 close。"""
    recs = []
    for i, r in enumerate(rows):
        close, vol = r[0], r[1]
        high = r[2] if len(r) > 2 else close
        recs.append(
            {
                "date": f"2026-01-{i + 1:02d}",
                "open": close,
                "close": close,
                "high": high,
                "low": close,
                "volume": vol,
            }
        )
    return pd.DataFrame(recs)


def test_down_02pct_on_higher_volume_is_dd():
    bars = _bars([(100.0, 1000), (99.8, 1001)])  # 恰好 -0.2% 且放量
    dds = ddt.detect_distribution_days(bars)
    assert len(dds) == 1
    assert dds[0].date == "2026-01-02"
    assert dds[0].status == "active"


def test_down_02pct_on_lower_volume_is_not_dd():
    bars = _bars([(100.0, 1000), (99.8, 1000)])  # 缩量下跌不算
    assert ddt.detect_distribution_days(bars) == []


def test_small_decline_on_higher_volume_is_not_dd():
    bars = _bars([(100.0, 1000), (99.9, 2000)])  # -0.1% 不够
    assert ddt.detect_distribution_days(bars) == []


def test_equal_volume_is_not_dd():
    bars = _bars([(100.0, 1000), (99.5, 1000)])  # 量未放大
    assert ddt.detect_distribution_days(bars) == []


def test_dd_expires_after_25_sessions():
    rows = [(100.0, 1000), (99.5, 2000)]  # DD 于第 2 天
    rows += [(99.5, 900)] * 30  # 之后 30 天平盘缩量
    bars = _bars(rows)
    dds = ddt.detect_distribution_days(bars)
    assert len(dds) == 1
    assert dds[0].status == "expired"
    assert dds[0].removal_reason == "expired_25_sessions"


def test_dd_invalidated_by_5pct_rally_via_high():
    rows = [(100.0, 1000), (99.0, 2000)]  # DD 收盘 99.0
    rows += [(99.0, 900)] * 3
    rows.append((104.5, 900, 104.0))  # 最高价 104.0 ≥ 99.0*1.05=103.95 → 失效
    bars = _bars(rows)
    dds = ddt.detect_distribution_days(bars)
    assert dds[0].status == "invalidated"
    assert dds[0].removal_reason == "rally_5pct"


def test_dd_not_invalidated_below_5pct():
    rows = [(100.0, 1000), (99.0, 2000)]
    rows.append((103.9, 900, 103.9))  # 103.9 < 103.95 → 仍有效
    bars = _bars(rows)
    dds = ddt.detect_distribution_days(bars)
    assert dds[0].status == "active"


def test_window_counts_d5_d15_d25():
    rows = [(100.0, 1000)]
    # 31 根K线；DD 位于第 11/21/28 根（1-based），age 分别为 20/10/3
    for i in range(2, 32):
        if i in (11, 21, 28):
            rows.append((rows[-1][0] * 0.99, 2000))  # -1% 放量 → DD
        else:
            rows.append((rows[-1][0], 900))  # 平盘缩量
    bars = _bars(rows)
    counts = ddt.window_counts(ddt.detect_distribution_days(bars), total_sessions=len(rows))
    assert counts["d5"] == 1
    assert counts["d15"] == 2
    assert counts["d25"] == 3


def test_invalidated_dd_excluded_from_counts():
    rows = [(100.0, 1000), (99.0, 2000)]  # DD
    rows.append((104.5, 900, 104.5))  # 失效
    rows += [(104.5, 900)] * 5
    bars = _bars(rows)
    dds = ddt.detect_distribution_days(bars)
    counts = ddt.window_counts(dds, total_sessions=len(rows))
    assert counts["d25"] == 0
