"""A股宏观日历 CLI：规则排期 + 可选最新指标值。

用法：
    python3 skills/ashare-economic-calendar/scripts/ashare_economic_calendar.py \
        --from 2026-12-01 --to 2027-01-31 --with-values --output-dir reports/

输出：reports/ashare_econ_calendar_YYYYMMDD.{md,json}
退出码：0 成功；2 缺少依赖（--with-values 时）。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import econ_math as em


def fetch_latest_values() -> dict:
    """尽力获取最新宏观值（失败项跳过，不阻断日历）。"""
    try:
        import akshare as ak
    except ImportError:
        return {}
    values: dict = {}

    def _latest(df, period_col):
        """按期间列排序取最新一行（接口返回顺序不保证）。"""
        return df.sort_values(period_col).iloc[-1]

    try:
        row = _latest(ak.macro_china_pmi(), "月份")
        values["PMI"] = {"period": str(row.get("月份")), "value": row.get("制造业-指数")}
    except Exception:
        pass
    try:
        row = _latest(ak.macro_china_cpi(), "月份")
        values["CPI同比%"] = {"period": str(row.get("月份")), "value": row.get("全国-同比增长")}
    except Exception:
        pass
    try:
        df = ak.macro_china_lpr()
        row = df.iloc[-1]
        values["LPR1Y%"] = {"period": str(row.get("TRADE_DATE")), "value": row.get("LPR1Y")}
        values["LPR5Y%"] = {"period": str(row.get("TRADE_DATE")), "value": row.get("LPR5Y")}
    except Exception:
        pass
    try:
        row = _latest(ak.macro_china_money_supply(), "月份")
        values["M2同比%"] = {
            "period": str(row.get("月份")),
            "value": row.get("货币和准货币(M2)-同比增长"),
        }
    except Exception:
        pass
    return values


def render_markdown(events: list[dict], window: dict, date_str: str, values: dict | None) -> str:
    lines = [
        f"# A股宏观日历（{date_str}）",
        "",
        f"窗口：{window['from']} → {window['to']}；共 {len(events)} 项。",
        "",
    ]
    if not events:
        lines += ["窗口内没有排期事件。"]
        return "\n".join(lines) + "\n"
    lines += ["| 日期 | 时间 | 指标 | 影响 | 说明 |", "|---|---|---|---|---|"]
    for e in events:
        lines.append(f"| {e['date']} | {e['time']} | {e['name']} | {e['impact']} | {e['note']} |")
    if values:
        lines += ["", "## 最新已公布值", "", "| 指标 | 期数 | 值 |", "|---|---|---|"]
        for name, v in values.items():
            lines.append(f"| {name} | {v['period']} | {v['value']} |")
    lines += ["", "> 日期为惯例排期（遇周末顺延），实际发布以官方通知为准；影响等级为经验标注。"]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股宏观日历（规则排期）")
    parser.add_argument("--from", dest="date_from", help="起始日期 YYYY-MM-DD（默认今天）")
    parser.add_argument("--to", dest="date_to", help="结束日期（默认 30 天后）")
    parser.add_argument("--with-values", action="store_true", help="附带最新已公布值")
    parser.add_argument("--output-dir", default="reports")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    today = datetime.now().strftime("%Y-%m-%d")
    date_from = args.date_from or today
    if args.date_to:
        date_to = args.date_to
    else:
        import pandas as pd

        date_to = str((pd.Timestamp(today) + pd.Timedelta(days=30)).date())
    events = em.generate_events(date_from, date_to)
    values = None
    if args.with_values:
        values = fetch_latest_values()
        if not values:
            print("警告: 最新宏观值不可用，仅输出日历", file=sys.stderr)

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    window = {"from": date_from, "to": date_to}
    md = render_markdown(events, window, date_str, values)
    (out_dir / f"ashare_econ_calendar_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {"date": date_str, "window": window, "events": events, "latest_values": values}
    (out_dir / f"ashare_econ_calendar_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_econ_calendar_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
