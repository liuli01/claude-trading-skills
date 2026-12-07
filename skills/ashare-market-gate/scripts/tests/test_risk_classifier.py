"""风险分级与三指数合成测试。

分级阈值（移植美股默认）：
- SEVERE: d25>=6 或 d15>=4；或（收盘<MA50 且 d25>=5）
- HIGH:   d25>=5 或 d15>=3 或 d5>=2
- CAUTION: d25>=3
- 否则 NORMAL
合成：任一 SEVERE→SEVERE；成长指数 HIGH→HIGH；主板 HIGH + 成长 CAUTION→HIGH；否则取最高。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import risk_classifier as rc
from models import IndexResult


def _idx(symbol, risk, role_hint=None):
    role = role_hint or ("growth" if symbol in ("sz399006", "sh000688") else "broad")
    return IndexResult(
        symbol=symbol,
        name=symbol,
        latest_date="2026-12-02",
        close=100.0,
        d5=0,
        d15=0,
        d25=0,
        below_ma50=None,
        risk_level=risk,
        ftd_state="NO_SIGNAL",
        ftd_detail={"role": role},
    )


class TestClassifyRisk:
    def test_normal_when_few_dds(self):
        assert rc.classify_risk(d5=0, d15=1, d25=2, market_below_ma=False) == "NORMAL"

    def test_caution_at_d25_3(self):
        assert rc.classify_risk(d5=0, d15=2, d25=3, market_below_ma=False) == "CAUTION"

    def test_high_at_d25_5(self):
        assert rc.classify_risk(d5=1, d15=2, d25=5, market_below_ma=False) == "HIGH"

    def test_high_at_d15_3(self):
        assert rc.classify_risk(d5=1, d15=3, d25=3, market_below_ma=False) == "HIGH"

    def test_high_at_d5_2(self):
        assert rc.classify_risk(d5=2, d15=2, d25=2, market_below_ma=False) == "HIGH"

    def test_severe_at_d25_6(self):
        assert rc.classify_risk(d5=0, d15=3, d25=6, market_below_ma=False) == "SEVERE"

    def test_severe_at_d15_4(self):
        assert rc.classify_risk(d5=2, d15=4, d25=4, market_below_ma=False) == "SEVERE"

    def test_severe_below_ma50_with_d25_5(self):
        assert rc.classify_risk(d5=1, d15=2, d25=5, market_below_ma=True) == "SEVERE"

    def test_no_severe_escalation_when_ma_unknown(self):
        # MA 数据不足（None）时不触发 MA 升级规则
        assert rc.classify_risk(d5=1, d15=2, d25=5, market_below_ma=None) == "HIGH"


class TestCombineGate:
    def test_any_severe_makes_severe(self):
        rs = [_idx("sh000001", "NORMAL"), _idx("sz399006", "SEVERE"), _idx("sh000688", "NORMAL")]
        assert rc.combine_gate_level(rs) == "SEVERE"

    def test_growth_high_makes_high(self):
        rs = [_idx("sh000001", "NORMAL"), _idx("sz399006", "HIGH"), _idx("sh000688", "CAUTION")]
        assert rc.combine_gate_level(rs) == "HIGH"

    def test_broad_high_plus_growth_caution_makes_high(self):
        rs = [_idx("sh000001", "HIGH"), _idx("sz399006", "CAUTION"), _idx("sh000688", "NORMAL")]
        assert rc.combine_gate_level(rs) == "HIGH"

    def test_broad_high_alone_stays_high(self):
        rs = [_idx("sh000001", "HIGH"), _idx("sz399006", "NORMAL"), _idx("sh000688", "NORMAL")]
        assert rc.combine_gate_level(rs) == "HIGH"

    def test_max_level_when_no_special_rule(self):
        rs = [_idx("sh000001", "NORMAL"), _idx("sz399006", "CAUTION"), _idx("sh000688", "NORMAL")]
        assert rc.combine_gate_level(rs) == "CAUTION"

    def test_position_cap_mapping(self):
        assert rc.position_cap("NORMAL") == 100
        assert rc.position_cap("CAUTION") == 60
        assert rc.position_cap("HIGH") == 30
        assert rc.position_cap("SEVERE") == 0
