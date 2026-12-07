"""财报日历数学测试（TDD red）。"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import calendar_math as cm


def test_next_disclosure_dates():
    assert cm.next_disclosure("2026-12-02")["due_date"] == "2027-04-30"
    assert cm.next_disclosure("2026-12-02")["period_label"] == "2026年报"
    assert cm.next_disclosure("2026-03-15")["due_date"] == "2026-04-30"
    assert cm.next_disclosure("2026-06-15")["due_date"] == "2026-08-31"
    assert cm.next_disclosure("2026-09-20")["due_date"] == "2026-10-31"


def test_normalize_schedule_prefers_actual():
    df = pd.DataFrame(
        {
            "股票代码": ["000001", "000002"],
            "股票简称": ["平安银行", "万科A"],
            "首次预约": ["2026-03-21", "2026-04-01"],
            "初次变更": [None, "2026-04-03"],
            "二次变更": [None, None],
            "三次变更": [None, None],
            "实际披露": ["2026-03-20", None],
        }
    )
    rows = cm.normalize_schedule(df)
    assert rows[0]["effective_date"] == "2026-03-20"  # 实际披露优先
    assert rows[0]["status"] == "actual"
    assert rows[1]["effective_date"] == "2026-04-03"  # 最新一次变更
    assert rows[1]["status"] == "scheduled"


def test_due_date_for_period_label():
    assert cm.due_date_for("2025年报") == "2026-04-30"
    assert cm.due_date_for("2026半年报") == "2026-08-31"
    assert cm.due_date_for("2026三季报") == "2026-10-31"
    assert cm.due_date_for("2026一季报") == "2026-04-30"


def test_group_by_window():
    rows = [
        {"code": "a", "name": "A", "effective_date": "2026-03-21"},
        {"code": "b", "name": "B", "effective_date": "2026-03-25"},
        {"code": "c", "name": "C", "effective_date": "2026-04-02"},
    ]
    grouped = cm.group_by_window(rows, "2026-03-01", "2026-03-31")
    assert list(grouped.keys()) == ["2026-03-21", "2026-03-25"]
    assert grouped["2026-03-21"][0]["code"] == "a"
