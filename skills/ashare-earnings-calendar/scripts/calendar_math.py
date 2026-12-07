"""财报日历：下一披露期推断、巨潮披露预约归一化、按日期分组。

巨潮接口仅支持「年报」「半年报」的逐只预约日期；一季报/三季报无预约接口，
按法定截止日（04-30 / 10-31）提示。
"""

from __future__ import annotations

import pandas as pd


def next_disclosure(today: str) -> dict:
    """返回下一披露期：period_label / due_date / season / note。"""
    d = pd.Timestamp(today)
    year = d.year
    if d <= pd.Timestamp(year=year, month=4, day=30):
        return {
            "period_label": f"{year - 1}年报",
            "due_date": f"{year}-04-30",
            "season": "年报",
            "note": "巨潮可查逐只预约日",
        }
    if d <= pd.Timestamp(year=year, month=8, day=31):
        return {
            "period_label": f"{year}半年报",
            "due_date": f"{year}-08-31",
            "season": "半年报",
            "note": "巨潮可查逐只预约日",
        }
    if d <= pd.Timestamp(year=year, month=10, day=31):
        return {
            "period_label": f"{year}三季报",
            "due_date": f"{year}-10-31",
            "season": "三季报",
            "note": "无预约接口，仅法定截止日",
        }
    return {
        "period_label": f"{year}年报",
        "due_date": f"{year + 1}-04-30",
        "season": "年报",
        "note": "下一年报预约通常在次年 1 月后公布",
    }


def due_date_for(period_label: str) -> str:
    """按报告期标签计算法定披露截止日。注意「半年报」以「年报」结尾，需先判。"""
    year = int("".join(ch for ch in period_label[:4] if ch.isdigit()))
    if period_label.endswith("半年报"):
        return f"{year}-08-31"
    if period_label.endswith("三季报"):
        return f"{year}-10-31"
    if period_label.endswith("一季报"):
        return f"{year}-04-30"
    return f"{year + 1}-04-30"  # 年报


def _pick_date(row: pd.Series) -> str | None:
    actual = row.get("实际披露")
    if pd.notna(actual):
        return str(pd.Timestamp(actual).date())
    for col in ("三次变更", "二次变更", "初次变更", "首次预约"):
        v = row.get(col)
        if pd.notna(v):
            return str(pd.Timestamp(v).date())
    return None


def _status(row: pd.Series) -> str:
    return "actual" if pd.notna(row.get("实际披露")) else "scheduled"


def normalize_schedule(df: pd.DataFrame) -> list[dict]:
    if df is None or df.empty:
        return []
    rows: list[dict] = []
    for _, row in df.iterrows():
        date = _pick_date(row)
        if not date:
            continue
        rows.append(
            {
                "code": str(row.get("股票代码", "")).strip(),
                "name": str(row.get("股票简称", "")),
                "effective_date": date,
                "status": _status(row),
                "first_scheduled": str(pd.Timestamp(row["首次预约"]).date())
                if pd.notna(row.get("首次预约"))
                else None,
            }
        )
    return rows


def group_by_window(rows: list[dict], from_date: str, to_date: str) -> dict[str, list[dict]]:
    start, end = pd.Timestamp(from_date), pd.Timestamp(to_date)
    grouped: dict[str, list[dict]] = {}
    for r in rows:
        d = pd.Timestamp(r["effective_date"])
        if start <= d <= end:
            grouped.setdefault(r["effective_date"], []).append(r)
    return dict(sorted(grouped.items()))
