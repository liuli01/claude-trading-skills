"""市场顶部风险评分测试（TDD red）。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import top_risk as tr


def test_gate_component():
    assert tr.gate_component("NORMAL") == 0
    assert tr.gate_component("CAUTION") == 20
    assert tr.gate_component("HIGH") == 40
    assert tr.gate_component("SEVERE") == 55


def test_breadth_component():
    assert tr.breadth_component(80) == 0  # 宽度强 → 无风险
    assert tr.breadth_component(50) == 10.0  # (70-50)*0.5
    assert tr.breadth_component(20) == 25.0  # (70-20)*0.5
    assert tr.breadth_component(0) == 35.0  # 上限 35


def test_rotation_component():
    assert tr.rotation_component("RISK_ON") == 0
    assert tr.rotation_component("NEUTRAL") == 5
    assert tr.rotation_component("RISK_OFF") == 15
    assert tr.rotation_component(None) == 5


def test_distribution_component():
    assert tr.distribution_component(0) == 0
    assert tr.distribution_component(2) == 5
    assert tr.distribution_component(3) == 12
    assert tr.distribution_component(5) == 20
    assert tr.distribution_component(8) == 20


def test_composite_levels():
    low = tr.composite_top_risk("NORMAL", breadth_score=85, rotation="RISK_ON", max_d25=0)
    high = tr.composite_top_risk("SEVERE", breadth_score=20, rotation="RISK_OFF", max_d25=6)
    assert low["level"] == "LOW"
    assert low["score"] < 25
    assert high["level"] == "EXTREME"
    assert high["score"] >= 75
    mid = tr.composite_top_risk("CAUTION", breadth_score=45, rotation="RISK_OFF", max_d25=3)
    assert mid["level"] in ("MEDIUM", "HIGH")
