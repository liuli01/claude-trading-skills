"""风格轮动（进攻 vs 防御）测试（TDD red）。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import theme_math as tm


def _stat(theme, r20, r60, breadth=50.0):
    return {"theme": theme, "ret_20d_median": r20, "ret_60d_median": r60, "breadth_pct": breadth}


def test_bucket_rotation_risk_on():
    stats = [
        _stat("AI算力", 0.08, 0.10, 70),
        _stat("半导体", 0.06, 0.08, 65),
        _stat("银行", -0.01, 0.02, 45),
        _stat("煤炭石油", -0.02, 0.01, 40),
    ]
    styles = {
        "AI算力": "offensive",
        "半导体": "offensive",
        "银行": "defensive",
        "煤炭石油": "defensive",
    }
    rot = tm.bucket_rotation(stats, styles)
    assert rot["offensive"]["ret_20d_median"] == 0.07
    assert rot["defensive"]["ret_20d_median"] == -0.015
    assert rot["spread_20d"] == 0.085
    assert rot["regime"] == "RISK_ON"


def test_bucket_rotation_risk_off():
    stats = [
        _stat("AI算力", -0.06, -0.05, 30),
        _stat("银行", 0.03, 0.03, 65),
        _stat("煤炭石油", 0.02, 0.02, 60),
    ]
    styles = {"AI算力": "offensive", "银行": "defensive", "煤炭石油": "defensive"}
    rot = tm.bucket_rotation(stats, styles)
    assert rot["regime"] == "RISK_OFF"
    assert rot["spread_20d"] < 0


def test_bucket_rotation_neutral_and_ignores_untyped():
    stats = [
        _stat("AI算力", 0.01, 0.01),
        _stat("银行", 0.005, 0.01),
        _stat("医药", 0.10, 0.10),  # 未标注风格 → 不计入
    ]
    styles = {"AI算力": "offensive", "银行": "defensive"}
    rot = tm.bucket_rotation(stats, styles)
    assert rot["regime"] == "NEUTRAL"
    assert rot["offensive"]["count"] == 1
    assert rot["defensive"]["count"] == 1
