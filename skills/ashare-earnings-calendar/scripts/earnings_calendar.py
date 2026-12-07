"""A股财报日历 CLI：按预约/变更/实际披露日期列出披露日程。

用法：
    # 默认：下一披露期 + 未来 60 天
    python3 skills/ashare-earnings-calendar/scripts/earnings_calendar.py --output-dir reports/

    # 指定报告期与窗口
    python3 skills/ashare-earnings-calendar/scripts/earnings_calendar.py \
        --period-label 2025年报 --from 2026-03-01 --to 2026-04-30

    # 离线 fixture
    python3 skills/ashare-earnings-calendar/scripts/earnings_calendar.py \
        --fixture-file disclosure.csv --period-label 2025年报 --from ... --to ...

输出：reports/ashare_earnings_calendar_YYYYMMDD.{md,json}
退出码：0 成功；1 数据不可用；2 缺少依赖。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import calendar_math as cm


def render_markdown(
    period_label: str,
    due_date: str,
    season: str,
    days: dict,
    date_str: str,
    note: str,
    max_per_day: int = 30,
) -> str:
    lines = [
        f"# A股财报日历（{date_str}）",
        "",
        f"报告期：**{period_label}**；法定截止：{due_date}；{note}",
        "",
    ]
    if not days:
        lines += [
            "窗口内没有预约/实际披露记录。",
            "> 若报告期尚未开始预约（如次年年报在 1 月前），属正常现象。",
        ]
        return "\n".join(lines) + "\n"
    total = sum(len(v) for v in days.values())
    lines += [f"窗口内共 {total} 家（{len(days)} 个披露日）。", ""]
    for date, rows in days.items():
        lines += [
            f"## {date}（{len(rows)} 家）",
            "",
            "| 代码 | 名称 | 状态 | 首次预约 |",
            "|---|---|---|---|",
        ]
        for r in rows[:max_per_day]:
            status = "已披露" if r["status"] == "actual" else "预约"
            lines.append(f"| {r['code']} | {r['name']} | {status} | {r['first_scheduled']} |")
        if len(rows) > max_per_day:
            lines.append(f"| … | 其余 {len(rows) - max_per_day} 家从略 | | |")
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股财报日历（预约/变更/实际披露）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--period-label", help="如 2025年报 / 2026半年报；缺省自动推断下一期")
    parser.add_argument("--from", dest="date_from", help="窗口起（YYYY-MM-DD）")
    parser.add_argument("--to", dest="date_to", help="窗口止（YYYY-MM-DD）")
    parser.add_argument("--fixture-file", help="离线模式：披露预约 CSV")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    today = datetime.now().strftime("%Y-%m-%d")
    info = cm.next_disclosure(today)
    period_label = args.period_label or info["period_label"]
    season = (
        "年报"
        if period_label.endswith("年报")
        else ("半年报" if period_label.endswith("半年报") else info["season"])
    )
    due_date = cm.due_date_for(period_label) if args.period_label else info["due_date"]
    date_from = args.date_from or today
    date_to = args.date_to or (pd.Timestamp(today) + pd.Timedelta(days=60)).strftime("%Y-%m-%d")

    if args.fixture_file:
        rows = cm.normalize_schedule(pd.read_csv(args.fixture_file))
        note = "离线 fixture"
    else:
        try:
            import akshare as ak
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-earnings-calendar/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        rows = []
        note = info["note"]
        if season in ("年报", "半年报"):
            try:
                df = ak.stock_report_disclosure(market="沪深京", period=period_label)
                rows = cm.normalize_schedule(df)
                note = f"巨潮披露日历（{len(rows)} 家）"
            except Exception as exc:
                print(
                    f"警告: {period_label} 披露日程不可用（{exc}），仅输出截止日提示",
                    file=sys.stderr,
                )
                note = "披露日程尚未公布，仅法定截止日"
        else:
            note = "该报告期无逐只预约接口，按法定截止日提示"

    days = cm.group_by_window(rows, date_from, date_to)
    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(period_label, due_date, season, days, date_str, note)
    (out_dir / f"ashare_earnings_calendar_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {
        "date": date_str,
        "period_label": period_label,
        "season": season,
        "due_date": due_date,
        "window": {"from": date_from, "to": date_to},
        "note": note,
        "days": days,
    }
    (out_dir / f"ashare_earnings_calendar_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_earnings_calendar_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
