"""stockbee_core K线几何与评分辅助测试。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import stockbee_core as sc


def _bar(o, c, h, lo, v=1000.0, amount=None):
    b = sc.Bar(date="2026-01-01", open=o, close=c, high=h, low=lo, volume=v)
    b.amount = amount
    return b


class TestCloseLocation:
    def test_close_at_high(self):
        assert sc.close_location_pct(_bar(9, 10, 10, 8)) == 100.0

    def test_close_at_low(self):
        assert sc.close_location_pct(_bar(9, 8, 10, 8)) == 0.0

    def test_flat_bar_returns_50(self):
        assert sc.close_location_pct(_bar(9, 9, 9, 9)) == 50.0


class TestWicks:
    def test_lower_wick_pct(self):
        # range=2, lower wick = min(9,9.5)-8 = 1 → 50%
        assert sc.lower_wick_pct(_bar(9.5, 9.0, 10, 8)) == 50.0

    def test_upper_wick_pct(self):
        # range=2, upper wick = 10-max(9,9.5) = 0.5 → 25%
        assert sc.upper_wick_pct(_bar(9.5, 9.0, 10, 8)) == 25.0

    def test_wick_to_body(self):
        # lower wick 1.0, body |9.5-9.0|=0.5 → 2.0
        assert sc.wick_to_body(_bar(9.5, 9.0, 10, 8)) == 2.0

    def test_wick_to_body_zero_body_returns_none(self):
        assert sc.wick_to_body(_bar(9.0, 9.0, 10, 8)) is None


class TestRiskDistanceScore:
    """分值移植自美股版：≤2.5→15, ≤4→12, ≤6→8, ≤8→5, ≤10→2, 其余→0。"""

    def test_bands(self):
        assert sc.risk_distance_score(2.0) == 15
        assert sc.risk_distance_score(3.0) == 12
        assert sc.risk_distance_score(5.0) == 8
        assert sc.risk_distance_score(7.0) == 5
        assert sc.risk_distance_score(9.0) == 2
        assert sc.risk_distance_score(11.0) == 0

    def test_zero_or_negative_returns_0(self):
        assert sc.risk_distance_score(0.0) == 0


class TestBoardLimitPct:
    def test_main_board(self):
        assert sc.board_limit_pct("600001") == 0.10
        assert sc.board_limit_pct("000001") == 0.10

    def test_gem_star(self):
        assert sc.board_limit_pct("300001") == 0.20
        assert sc.board_limit_pct("301001") == 0.20
        assert sc.board_limit_pct("688001") == 0.20

    def test_bse(self):
        assert sc.board_limit_pct("430001") == 0.30
        assert sc.board_limit_pct("830001") == 0.30

    def test_none_defaults_main(self):
        assert sc.board_limit_pct(None) == 0.10
