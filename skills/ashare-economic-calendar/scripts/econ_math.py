"""A股宏观日历规则排期（无逐条官方日历接口时的确定性近似）。

规则（按惯例日期，遇周末顺延到下一工作日）：
- 官方PMI：每月最后一天 09:30
- CPI/PPI：每月 9 日 09:30
- 进出口：每月 8 日 11:00
- 金融数据（M2/社融）：每月 12 日 16:00
- 工业增加值/社零/固投：每月 15 日 10:00
- LPR：每月 20 日 09:15
- GDP：1/4/7/10 月 17 日 10:00
"""

from __future__ import annotations

import calendar
from datetime import timedelta

import pandas as pd

GDP_LABELS = {
    1: "GDP（四季度/全年）",
    4: "GDP（一季度）",
    7: "GDP（二季度/上半年）",
    10: "GDP（三季度）",
}


def shift_to_weekday(date_str: str) -> str:
    d = pd.Timestamp(date_str)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return str(d.date())


def _month_events(year: int, month: int) -> list[dict]:
    last_day = calendar.monthrange(year, month)[1]
    rules = [
        ("官方PMI", last_day, "09:30", "High", "制造业与非制造业景气度"),
        ("CPI/PPI", 9, "09:30", "High", "通胀数据"),
        ("进出口", 8, "11:00", "Medium", "外贸数据"),
        ("金融数据（M2/社融）", 12, "16:00", "High", "信贷与社融（日期以央行发布为准）"),
        ("工业增加值/社零/固投", 15, "10:00", "High", "经济活动数据"),
        ("LPR", 20, "09:15", "Medium", "贷款市场报价利率"),
    ]
    events = []
    for name, day, time, impact, note in rules:
        d = pd.Timestamp(year=year, month=month, day=min(day, last_day))
        d = pd.Timestamp(shift_to_weekday(str(d.date())))
        events.append(
            {"name": name, "date": str(d.date()), "time": time, "impact": impact, "note": note}
        )
    if month in GDP_LABELS:
        d = pd.Timestamp(shift_to_weekday(str(pd.Timestamp(year=year, month=month, day=17).date())))
        events.append(
            {
                "name": GDP_LABELS[month],
                "date": str(d.date()),
                "time": "10:00",
                "impact": "High",
                "note": "国内生产总值",
            }
        )
    return events


def generate_events(start_date: str, end_date: str) -> list[dict]:
    start, end = pd.Timestamp(start_date), pd.Timestamp(end_date)
    if end < start:
        return []
    events: list[dict] = []
    cursor = start.replace(day=1)
    while cursor <= end:
        events.extend(_month_events(cursor.year, cursor.month))
        cursor = (cursor + pd.offsets.MonthBegin(1)).normalize()
    in_window = [e for e in events if start <= pd.Timestamp(e["date"]) <= end]
    return sorted(in_window, key=lambda e: (e["date"], e["time"]))
