"""FTD_WINDOW 标签回归测试：反弹第4-10天未触发FTD时状态应为 FTD_WINDOW。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ftd_tracker as ft
from test_ftd_tracker import _correction_then_rally  # noqa: E402


def test_day5_without_ftd_is_ftd_window():
    # ftd_vol_boost=False → 大涨日不放量，不构成 FTD；第5天应处于 FTD 窗口
    bars = _correction_then_rally(ftd_gain=1.0, ftd_day=5, ftd_vol_boost=False)
    r = ft.track_ftd(bars, ftd_gain_pct=1.0)
    assert r["state"] == "FTD_WINDOW"
    assert r["rally_day"] == 5
