"""A股涨停研究 CLI：统计涨停事件后的次日/5日表现（按板别与市值分层）。

用法：
    # 在线：快照粗筛后取样，扫描近 120 个交易日的涨停事件
    python3 skills/ashare-mover-study/scripts/study_movers.py --output-dir reports/

    # 离线 fixture（bars 目录 + 可选 meta.csv）
    python3 skills/ashare-mover-study/scripts/study_movers.py \
        --fixture-dir <dir> --meta-file <csv> --output-dir <dir>

输出：reports/ashare_movers_YYYYMMDD.{md,json}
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
import mover_math as mm

_REPO_ROOT = Path(__file__).resolve().parents[3]
_REPO_SCRIPTS = _REPO_ROOT / "scripts"
_ASHARE = _REPO_SCRIPTS / "ashare"
for p in (str(_ASHARE), str(_REPO_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

GATE_STATE_FILE = _REPO_ROOT / "data" / "ashare" / "market_gate.json"
MIN_PRICE, MAX_PRICE, MIN_FLOAT_MV_YI, MIN_TURNOVER = 3.0, 300.0, 20.0, 0.5
LOOKBACK_BARS = 120


def load_gate(gate_file: Path | None) -> dict | None:
    if gate_file and gate_file.exists():
        return json.loads(gate_file.read_text(encoding="utf-8"))
    return None


def cap_tier(float_mv_yi: float | None) -> str:
    if float_mv_yi is None:
        return "unknown"
    if float_mv_yi < 50:
        return "small"
    if float_mv_yi < 200:
        return "mid"
    return "large"


def collect_events(
    bars: pd.DataFrame,
    code: str,
    float_mv_yi: float | None,
    name: str,
    lookback: int = LOOKBACK_BARS,
) -> list[dict]:
    days = mm.limit_up_days(bars, code)
    start = max(0, len(bars) - lookback)
    events: list[dict] = []
    for idx in days:
        if idx < start:
            continue
        out = mm.forward_outcomes(bars, idx)
        if out is None:
            continue
        events.append(
            {
                "code": code,
                "name": name,
                "date": str(pd.Timestamp(bars["date"].iloc[idx]).date()),
                "board": mm.board_label(code),
                "cap_tier": cap_tier(float_mv_yi),
                **out,
            }
        )
    return events


def render_markdown(
    events: list[dict],
    by_board: dict,
    by_tier: dict,
    gate: dict | None,
    date_str: str,
    scanned: int,
) -> str:
    lines = [f"# A股涨停研究（{date_str}）", ""]
    if gate:
        lines.append(f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）")
        lines.append("")
    lines += [
        f"扫描 {scanned} 只，近 {LOOKBACK_BARS} 个交易日共 {len(events)} 次涨停事件。",
        "",
        "> 涨停幅度按板别：主板 10%、创业板/科创板 20%、北交所 30%；ST 已剔除。",
        "",
        "## 按板别",
        "",
        "| 板别 | 事件数 | 次日胜率 | 平均次日 | 平均跳空 | 5日最大 | 5日收盘 |",
        "|---|---|---|---|---|---|---|",
    ]
    for board, s in by_board.items():
        lines.append(
            f"| {board} | {s['count']} | {s['next_day_win_rate']} "
            f"| {s['avg_next_day_gain'] * 100:+.2f}% | {s['avg_next_open_gap'] * 100:+.2f}% "
            f"| {s['avg_max_5d_gain'] * 100:+.2f}% | {s['avg_close_5d_gain'] * 100:+.2f}% |"
        )
    lines += [
        "",
        "## 按市值分层",
        "",
        "| 层级 | 事件数 | 次日胜率 | 平均次日 | 平均跳空 | 5日最大 | 5日收盘 |",
        "|---|---|---|---|---|---|---|",
    ]
    for tier, s in by_tier.items():
        lines.append(
            f"| {tier} | {s['count']} | {s['next_day_win_rate']} "
            f"| {s['avg_next_day_gain'] * 100:+.2f}% | {s['avg_next_open_gap'] * 100:+.2f}% "
            f"| {s['avg_max_5d_gain'] * 100:+.2f}% | {s['avg_close_5d_gain'] * 100:+.2f}% |"
        )
    lines += [
        "",
        "## 最近事件（前 20 条）",
        "",
        "| 日期 | 代码 | 名称 | 板别 | 层级 | 次日跳空 | 次日收益 | 5日最大 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    recent = sorted(events, key=lambda e: e["date"], reverse=True)[:20]
    for e in recent:
        lines.append(
            f"| {e['date']} | {e['code']} | {e['name']} | {e['board']} | {e['cap_tier']} "
            f"| {e['next_open_gap'] * 100:+.2f}% | {e['next_day_gain'] * 100:+.2f}% "
            f"| {e['max_5d_gain'] * 100:+.2f}% |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股涨停研究（板别/市值分层的事件后统计）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--max-stocks", type=int, default=300)
    parser.add_argument("--lookback", type=int, default=LOOKBACK_BARS)
    parser.add_argument(
        "--gate-file", help="市场闸门 JSON；缺省自动找 data/ashare/market_gate.json"
    )
    parser.add_argument("--no-gate", action="store_true")
    parser.add_argument("--fixture-dir", help="离线模式：从该目录读 <code>.csv 日线")
    parser.add_argument("--meta-file", help="离线模式配套：code/name/float_mv_yi CSV")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    events: list[dict] = []
    scanned = 0
    if args.fixture_dir:
        meta = pd.read_csv(args.meta_file, dtype={"code": str}) if args.meta_file else None
        for path in sorted(Path(args.fixture_dir).glob("*.csv")):
            if path.stem == "meta":
                continue
            bars = pd.read_csv(path)
            code = path.stem
            name, mv = code, None
            if meta is not None and code in set(meta["code"]):
                row = meta.loc[meta["code"] == code]
                name = str(row["name"].iloc[0])
                mv = float(row["float_mv_yi"].iloc[0])
            scanned += 1
            events.extend(collect_events(bars, code, mv, name, args.lookback))
    else:
        try:
            import akshare  # noqa: F401
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-mover-study/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        import data_layer as dl

        snapshot = dl.get_snapshot()
        if snapshot.empty:
            print("错误: 快照为空", file=sys.stderr)
            return 1
        df = snapshot[~snapshot["is_index"]].copy()
        df = df[~df["name"].str.contains("ST|退", na=False)]
        df = df[df["price"].between(MIN_PRICE, MAX_PRICE)]
        df = df[df["float_mv_yi"] >= MIN_FLOAT_MV_YI]
        df = df[df["turnover_rate"] >= MIN_TURNOVER]
        df = df.sort_values("turnover_wan", ascending=False).head(args.max_stocks)
        print(f"取样 {len(df)} 只，补日线并扫描涨停事件...", flush=True)
        res = dl.update_bars_cache(list(df["code"]))
        failed = set(res["failed"])
        for _, row in df.iterrows():
            if row["code"] in failed:
                continue
            scanned += 1
            events.extend(
                collect_events(
                    dl.get_daily_bars(row["code"]),
                    row["code"],
                    row.get("float_mv_yi"),
                    row["name"],
                    args.lookback,
                )
            )
        if not events:
            print("警告: 未检测到涨停事件", file=sys.stderr)

    by_board = mm.aggregate_stats(events, group_key="board")
    by_tier = mm.aggregate_stats(events, group_key="cap_tier")
    gate = None
    if not args.no_gate:
        gate_file = Path(args.gate_file) if args.gate_file else GATE_STATE_FILE
        gate = load_gate(gate_file)

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(events, by_board, by_tier, gate, date_str, scanned)
    (out_dir / f"ashare_movers_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {
        "date": date_str,
        "scanned": scanned,
        "lookback": args.lookback,
        "gate": gate,
        "by_board": by_board,
        "by_tier": by_tier,
        "events": events,
    }
    (out_dir / f"ashare_movers_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_movers_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
