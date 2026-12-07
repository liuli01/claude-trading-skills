"""外盘信号数学模块测试（TDD red）。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import global_math as gm


def test_pct_change():
    assert abs(gm.pct_change(100.0, 99.0) - (-1.0)) < 1e-9
    assert abs(gm.pct_change(100.0, 102.5) - 2.5) < 1e-9
    assert gm.pct_change(0.0, 100.0) is None
    assert gm.pct_change(-5.0, 100.0) is None


def test_us_overnight_tech_led_selloff():
    # 纳指深跌、标普温和、道指小跌 → 科技领跌 RISK_OFF
    stats = [
        {"symbol": ".DJI", "name": "道指", "pct": -0.77},
        {"symbol": ".INX", "name": "标普500", "pct": -1.47},
        {"symbol": ".IXIC", "name": "纳指", "pct": -2.37},
    ]
    out = gm.us_overnight(stats)
    assert out["signal"] == "RISK_OFF"
    assert "纳指" in out["worst"]


def test_us_overnight_broad_soft():
    # 三指数都小幅下跌但无科技领跌 → SOFT_OFF
    stats = [
        {"symbol": ".DJI", "name": "道指", "pct": -0.5},
        {"symbol": ".INX", "name": "标普500", "pct": -0.4},
        {"symbol": ".IXIC", "name": "纳指", "pct": -0.6},
    ]
    out = gm.us_overnight(stats)
    assert out["signal"] == "SOFT_OFF"


def test_us_overnight_neutral_up():
    # 普涨 → RISK_ON
    stats = [
        {"symbol": ".DJI", "name": "道指", "pct": 0.5},
        {"symbol": ".INX", "name": "标普500", "pct": 0.6},
        {"symbol": ".IXIC", "name": "纳指", "pct": 1.2},
    ]
    out = gm.us_overnight(stats)
    assert out["signal"] == "RISK_ON"


def test_asia_morning_panic():
    # 日韩任一大跌 → PANIC
    stats = [
        {"symbol": "日经225指数", "name": "日经225", "pct": -2.1},
        {"symbol": "首尔综合指数", "name": "首尔综合", "pct": -0.5},
    ]
    out = gm.asia_morning(stats)
    assert out["signal"] == "PANIC"


def test_asia_morning_soft():
    # 温和走弱 → SOFT
    stats = [
        {"symbol": "日经225指数", "name": "日经225", "pct": -0.02},
        {"symbol": "首尔综合指数", "name": "首尔综合", "pct": -0.51},
    ]
    out = gm.asia_morning(stats)
    assert out["signal"] == "SOFT"


def test_asia_morning_neutral():
    # 平盘附近 → NEUTRAL
    stats = [
        {"symbol": "日经225指数", "name": "日经225", "pct": 0.1},
        {"symbol": "首尔综合指数", "name": "首尔综合", "pct": -0.2},
    ]
    out = gm.asia_morning(stats)
    assert out["signal"] == "NEUTRAL"


def test_asia_morning_ignores_stale():
    # 台湾加权数据滞后（stale=True）大跌，不应触发 PANIC
    stats = [
        {"symbol": "日经225指数", "name": "日经225", "pct": -0.02},
        {"symbol": "首尔综合指数", "name": "首尔综合", "pct": -0.51},
        {"symbol": "中国台湾加权指数", "name": "台湾加权", "pct": -2.57, "stale": True},
    ]
    out = gm.asia_morning(stats)
    assert out["signal"] == "SOFT"
    assert out["worst"] == "首尔综合"


def test_asia_morning_all_stale_neutral():
    stats = [
        {"symbol": "中国台湾加权指数", "name": "台湾加权", "pct": -2.57, "stale": True},
    ]
    out = gm.asia_morning(stats)
    assert out["signal"] == "NEUTRAL"


def test_synthesize_panic_dominates():
    us = {"signal": "SOFT_OFF"}
    asia = {"signal": "PANIC"}
    out = gm.synthesize(us, asia)
    assert out["signal"] == "SELL_BIAS"


def test_synthesize_cautious():
    us = {"signal": "RISK_OFF"}
    asia = {"signal": "SOFT"}
    out = gm.synthesize(us, asia)
    assert out["signal"] == "CAUTIOUS"


def test_synthesize_neutral():
    us = {"signal": "NEUTRAL"}
    asia = {"signal": "NEUTRAL"}
    out = gm.synthesize(us, asia)
    assert out["signal"] == "NEUTRAL"


def test_synthesize_risk_on():
    us = {"signal": "RISK_ON"}
    asia = {"signal": "RISK_ON"}
    out = gm.synthesize(us, asia)
    assert out["signal"] == "RISK_ON"
