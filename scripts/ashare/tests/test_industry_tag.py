"""industry_tag 测试（TDD）：行业粗分 + 纳指隔夜行业拖累映射。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import industry_tag as it


def test_classify_pharma():
    assert it.classify("恒瑞医药") == "医药"
    assert it.classify("科伦药业") == "医药"
    assert it.classify("药明康德") == "医药"
    assert it.classify("智飞生物") == "医药"


def test_classify_semi():
    assert it.classify("中芯国际") == "半导体"
    assert it.classify("澜起科技") == "半导体"
    assert it.classify("华虹公司") == "半导体"


def test_classify_other():
    assert it.classify("贵州茅台") == "其他"
    assert it.classify("中远海控") == "其他"


def test_industry_drag_bad_night():
    d = it.industry_drag(-2.0)
    assert d["医药"] is not None and d["半导体"] is not None
    assert d["半导体"] < d["医药"]  # 半导体拖累更大


def test_industry_drag_good_night():
    d = it.industry_drag(2.0)
    assert d["半导体"] > d["医药"] > 0  # 半导体受益更大


def test_industry_drag_flat():
    d = it.industry_drag(0.0)
    assert abs(d["医药"]) <= 0.35 and abs(d["半导体"]) <= 0.5


def test_sell_bias_policy_half_for_all():
    assert it.sell_bias_policy("半导体") == "half"
    assert it.sell_bias_policy("医药") == "half"
    assert it.sell_bias_policy("其他") == "half"
