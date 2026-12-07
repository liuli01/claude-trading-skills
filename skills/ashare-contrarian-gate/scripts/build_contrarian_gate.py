"""A股逆向闸门 CLI：消费「利好不涨」报告 + 价格行为 → READY/WATCH/REJECT。

用法：
    python3 skills/ashare-contrarian-gate/scripts/build_contrarian_gate.py --output-dir reports/
    python3 skills/ashare-contrarian-gate/scripts/build_contrarian_gate.py \
        --input reports/ashare_news_failure_20261202.json

输出：reports/ashare_contrarian_gate_YYYYMMDD.{md,json}
退出码：0 成功；1 无输入。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate_math as gm

_REPO_ROOT = Path(__file__).resolve().parents[3]
_REPO_SCRIPTS = _REPO_ROOT / "scripts"
_ASHARE = _REPO_SCRIPTS / "ashare"
for p in (str(_ASHARE), str(_REPO_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

REPORTS_DIR = _REPO_ROOT / "reports"


def _latest_failure_report() -> Path | None:
    files = sorted(REPORTS_DIR.glob("ashare_news_failure_*.json"))
    return files[-1] if files else None


def _event_index(bars: pd.DataFrame, event_date: str) -> int | None:
    dates = pd.to_datetime(bars["date"]).dt.strftime("%Y-%m-%d")
    hits = dates[dates == event_date]
    return int(hits.index[0]) if not hits.empty else None


def render_markdown(cands: list[dict], date_str: str) -> str:
    order = {"READY": 0, "WATCH": 1, "REJECT": 2}
    rows = sorted(cands, key=lambda c: (order[c["setup_status"]], -c.get("total", 0)))
    lines = [
        f"# A股逆向闸门（{date_str}）",
        "",
        "> 信号来自「利好不涨」；价格行为：跌破 MA20 且 MA20 下行 → READY；"
        "事件后创新高 → REJECT；其余 WATCH。",
        "",
        "| 代码 | 名称 | 信号等级 | 总分 | 事件日 | 低于MA20 | MA20下行 | 事件后新高 | 状态 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for c in rows:
        lines.append(
            f"| {c['code']} | {c['name']} | {c['grade']} | {c.get('total')} "
            f"| {c['event_date']} | {'是' if c['below_ma20'] else '否'} "
            f"| {'是' if c['ma20_declining'] else '否'} "
            f"| {'是' if c['new_high_after_event'] else '否'} | {c['setup_status']} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股逆向闸门（READY/WATCH/REJECT）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--input", help="「利好不涨」报告 JSON；缺省取最新")
    parser.add_argument("--fixture-dir", help="离线模式：bars 目录")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    input_path = Path(args.input) if args.input else _latest_failure_report()
    if not input_path or not input_path.exists():
        print(
            "错误: 找不到「利好不涨」报告，请先运行 ashare-news-reaction-failure", file=sys.stderr
        )
        return 1
    payload = json.loads(input_path.read_text(encoding="utf-8"))
    failures = payload.get("candidates", [])

    if args.fixture_dir:
        bars_dir = Path(args.fixture_dir) / "bars"
        get_bars = lambda code: pd.read_csv(bars_dir / f"{code}.csv")  # noqa: E731
    else:
        try:
            import akshare  # noqa: F401
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-contrarian-gate/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        import data_layer as dl

        get_bars = dl.get_daily_bars

    cands: list[dict] = []
    for c in failures:
        code = str(c["code"])
        try:
            bars = get_bars(code)
        except Exception:
            continue
        idx = _event_index(bars, c.get("event_date", ""))
        if idx is None:
            continue
        action = gm.assess_price_action(bars, idx)
        cands.append(
            {
                "code": code,
                "name": c.get("name", ""),
                "grade": c.get("grade", "C"),
                "total": c.get("total"),
                "event_date": c.get("event_date"),
                **action,
                "setup_status": gm.gate_status(c.get("grade", "C"), action),
            }
        )

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(cands, date_str)
    (out_dir / f"ashare_contrarian_gate_{date_str}.md").write_text(md, encoding="utf-8")
    out_payload = {"date": date_str, "input": str(input_path), "candidates": cands}
    (out_dir / f"ashare_contrarian_gate_{date_str}.json").write_text(
        json.dumps(out_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_contrarian_gate_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
