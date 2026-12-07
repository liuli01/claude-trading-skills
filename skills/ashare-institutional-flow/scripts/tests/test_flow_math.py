"""机构流向评分测试（TDD red）。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import flow_math as fm


def test_lhb_component():
    assert fm.score_lhb(net_ratio_pct=2.5) == 40
    assert fm.score_lhb(net_ratio_pct=1.2) == 30
    assert fm.score_lhb(net_ratio_pct=0.3) == 15
    assert fm.score_lhb(net_ratio_pct=-1.0) == 0
    assert fm.score_lhb(net_ratio_pct=None) is None  # 未上榜


def test_institute_component():
    assert fm.score_institute(delta_pp=1.5) == 30
    assert fm.score_institute(delta_pp=0.6) == 20
    assert fm.score_institute(delta_pp=0.2) == 10
    assert fm.score_institute(delta_pp=-0.2) == 0
    assert fm.score_institute(delta_pp=None) is None


def test_holders_component():
    assert fm.score_holders(delta_pct=-15.0) == 30
    assert fm.score_holders(delta_pct=-7.0) == 20
    assert fm.score_holders(delta_pct=-3.0) == 10
    assert fm.score_holders(delta_pct=2.0) == 0
    assert fm.score_holders(delta_pct=None) is None


def test_composite_normalized():
    full = fm.composite(lhb=40, institute=30, holders=30)
    assert full["score"] == 100.0
    assert full["grade"] == "STRONG"
    partial = fm.composite(lhb=30, institute=None, holders=20)
    assert partial["score"] == 71.4  # 50 / 70（缺失成分按可用权重归一）
    none = fm.composite(lhb=None, institute=None, holders=None)
    assert none["score"] is None
    assert none["grade"] == "NA"


def test_grade_bands():
    assert fm.grade(75) == "STRONG"
    assert fm.grade(55) == "NEUTRAL"
    assert fm.grade(30) == "WEAK"


def test_single_component_capped_at_neutral():
    # 只有户数一个成分（即便满分）也不能评为 STRONG
    out = fm.composite(lhb=None, institute=None, holders=30)
    assert out["score"] == 60.0
    assert out["grade"] == "NEUTRAL"
    assert out["available_count"] == 1
