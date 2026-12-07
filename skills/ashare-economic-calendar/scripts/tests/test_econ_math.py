"""宏观日历规则测试（TDD red）。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import econ_math as em


def test_shift_to_weekday():
    assert em.shift_to_weekday("2026-12-20") == "2026-12-21"  # 周日 → 周一
    assert em.shift_to_weekday("2026-12-19") == "2026-12-21"  # 周六 → 周一
    assert em.shift_to_weekday("2026-12-18") == "2026-12-18"  # 周五不变


def test_generate_december_events():
    events = em.generate_events("2026-12-01", "2026-12-31")
    names = {e["name"]: e for e in events}
    assert "官方PMI" in names
    assert names["官方PMI"]["date"] == "2026-12-31"
    assert "CPI/PPI" in names
    assert names["CPI/PPI"]["date"] == "2026-12-09"
    assert "LPR" in names
    assert names["LPR"]["date"] == "2026-12-21"  # 20 日为周日，顺延


def test_generate_gdp_quarter():
    events = em.generate_events("2027-01-01", "2027-01-31")
    assert any(e["name"] == "GDP（四季度/全年）" for e in events)


def test_events_sorted_and_windowed():
    events = em.generate_events("2026-12-01", "2027-01-31")
    dates = [e["date"] for e in events]
    assert dates == sorted(dates)
    assert all("2026-12-01" <= d <= "2027-01-31" for d in dates)
