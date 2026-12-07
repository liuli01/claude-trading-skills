"""A股财报后反应分析 CLI：5 因子评分（跳空/趋势/量能/MA200/MA50）。

用法：
    # 在线：近 5 个自然日内公告的定期报告
    python3 skills/ashare-earnings-reaction/scripts/analyze_earnings_reactions.py --output-dir reports/

    # 离线 fixture
    python3 skills/ashare-earnings-reaction/scripts/analyze_earnings_reactions.py \
        --fixture-dir <dir> --output-dir <dir>

输出：reports/ashare_earnings_reaction_YYYYMMDD.{md,json}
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
import earnings_reaction as er

_REPO_ROOT = Path(__file__).resolve().parents[3]
_REPO_SCRIPTS = _REPO_ROOT / "scripts"
_ASHARE = _REPO_SCRIPTS / "ashare"
for p in (str(_ASHARE), str(_REPO_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

GATE_STATE_FILE = _REPO_ROOT / "data" / "ashare" / "market_gate.json"
_REPORT_PERIODS = ((12, 31, 120), (9, 30, 31), (6, 30, 62), (3, 31, 30))
MIN_PRICE, MAX_PRICE, MIN_FLOAT_MV_YI, MIN_TURNOVER = 3.0, 300.0, 20.0, 0.5


def load_gate(gate_file: Path | None) -> dict | None:
    if gate_file and gate_file.exists():
        return json.loads(gate_file.read_text(encoding="utf-8"))
    return None


def latest_report_date(today: str) -> str:
    d = pd.Timestamp(today)
    for month, day, lag in _REPORT_PERIODS:
        cand = pd.Timestamp(year=d.year, month=month, day=day)
        if cand + pd.Timedelta(days=lag) <= d:
            return cand.strftime("%Y%m%d")
    return pd.Timestamp(year=d.year - 1, month=9, day=30).strftime("%Y%m%d")


def parse_events(df: pd.DataFrame) -> dict[str, dict]:
    if df is None or df.empty:
        return {}
    out: dict[str, dict] = {}
    for _, row in df.iterrows():
        code = str(row.get("股票代码", "")).strip()
        announce = str(row.get("最新公告日期", "")).strip()
        if not code or not announce or announce == "nan":
            continue
        try:
            yoy = round(float(row.get("净利润-同比增长")), 2)
        except (TypeError, ValueError):
            yoy = None
        out[code] = {
            "name": str(row.get("股票简称", "")),
            "earnings_yoy": yoy,
            "announce_date": announce,
        }
    return out


def within_lookback(announce: str, today: str, days: int) -> bool:
    try:
        a = pd.Timestamp(announce)
    except (TypeError, ValueError):
        return False
    return pd.Timedelta(0) <= (pd.Timestamp(today) - a) <= pd.Timedelta(days=days)


def event_index(bars: pd.DataFrame, announce_date: str) -> int | None:
    dates = pd.to_datetime(bars["date"])
    after = dates > pd.Timestamp(announce_date)
    return int(after.to_numpy().argmax()) if after.any() else None


def evaluate(event: dict, bars: pd.DataFrame) -> dict | None:
    idx = event_index(bars, event["announce_date"])
    metrics = er.event_metrics(bars, idx) if idx is not None else None
    if metrics is None:
        return None
    closes = pd.to_numeric(bars["close"], errors="coerce").dropna().to_numpy(float)
    above_200, above_50 = er.ma_position(closes)
    comp = er.composite(
        metrics["gap_pct"], metrics["trend_pct"], metrics["volume_ratio"], above_200, above_50
    )
    return {**metrics, **comp, "above_ma200": above_200, "above_ma50": above_50}


def render_markdown(cands: list[dict], gate: dict | None, date_str: str) -> str:
    lines = [f"# A股财报后反应分析（{date_str}）", ""]
    if gate:
        lines.append(f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）")
        lines.append("")
    lines += [
        "> 5 因子：跳空 25% / 财报前趋势 30% / 量能 20% / MA200 15% / MA50 10%；"
        "A ≥85，B ≥70，C ≥55，D <55。",
        "",
        "| 代码 | 名称 | 等级 | 总分 | 跳空% | 趋势% | 量比 | MA200 | MA50 | 净利同比% | 公告日 |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in cands:
        fs = c["factor_scores"]
        lines.append(
            f"| {c['code']} | {c['name']} | {c['grade']} | {c['score']} "
            f"| {c['gap_pct']:+.2f} | {c['trend_pct'] if c['trend_pct'] is not None else '-'} "
            f"| {c['volume_ratio'] if c['volume_ratio'] is not None else '-'} "
            f"| {fs['ma200']} | {fs['ma50']} "
            f"| {c['earnings_yoy'] if c['earnings_yoy'] is not None else '-'} "
            f"| {c['announce_date']} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股财报后反应分析（5 因子评分）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--lookback-days", type=int, default=5)
    parser.add_argument("--min-gap", type=float, default=2.0, help="最小跳空%")
    parser.add_argument("--min-score", type=float, default=0.0)
    parser.add_argument(
        "--max-candidates",
        type=int,
        default=300,
        help="在线模式：按净利同比绝对值取前 N 只公告事件",
    )
    parser.add_argument(
        "--gate-file", help="市场闸门 JSON；缺省自动找 data/ashare/market_gate.json"
    )
    parser.add_argument("--no-gate", action="store_true")
    parser.add_argument("--fixture-dir", help="离线模式目录（fundamentals/snapshot/bars）")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    today = datetime.now().strftime("%Y-%m-%d")
    candidates: list[dict] = []
    if args.fixture_dir:
        fix = Path(args.fixture_dir)
        events = parse_events(pd.read_csv(fix / "fundamentals.csv", dtype={"股票代码": str}))
        snapshot = pd.read_csv(fix / "snapshot.csv", dtype={"code": str})
        for _, row in snapshot.iterrows():
            code = row["code"]
            ev = events.get(code)
            bars_path = fix / "bars" / f"{code}.csv"
            if not ev or not bars_path.exists():
                continue
            info = evaluate(ev, pd.read_csv(bars_path))
            if info is None or info["gap_pct"] < args.min_gap or info["score"] < args.min_score:
                continue
            candidates.append({"code": code, **ev, **info})
    else:
        try:
            import akshare as ak  # noqa: F401
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-earnings-reaction/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        import data_layer as dl

        try:
            raw = ak.stock_yjbb_em(date=latest_report_date(today))
        except Exception as exc:
            print(f"错误: 业绩报表拉取失败（{exc}）", file=sys.stderr)
            return 1
        events = parse_events(raw)
        snapshot = dl.get_snapshot()
        if snapshot.empty:
            print("错误: 快照为空", file=sys.stderr)
            return 1
        snap = snapshot.set_index("code")
        pool = [
            (code, ev)
            for code, ev in events.items()
            if within_lookback(ev["announce_date"], today, args.lookback_days)
            and code in snap.index
        ]
        pool.sort(key=lambda kv: -abs(kv[1]["earnings_yoy"] or 0))
        pool = pool[: args.max_candidates]
        print(f"近 {args.lookback_days} 日公告事件 {len(pool)} 只，补日线...", flush=True)
        res = dl.update_bars_cache([c for c, _ in pool])
        failed = set(res["failed"])
        for code, ev in pool:
            if code in failed:
                continue
            row = snap.loc[code]
            if not (MIN_PRICE <= float(row["price"]) <= MAX_PRICE):
                continue
            if float(row["float_mv_yi"]) < MIN_FLOAT_MV_YI:
                continue
            if float(row["turnover_rate"]) < MIN_TURNOVER:
                continue
            info = evaluate(ev, dl.get_daily_bars(code))
            if info is None or info["gap_pct"] < args.min_gap or info["score"] < args.min_score:
                continue
            candidates.append({"code": code, "name": ev["name"], **ev, **info})

    candidates.sort(key=lambda c: -c["score"])
    gate = None
    if not args.no_gate:
        gate_file = Path(args.gate_file) if args.gate_file else GATE_STATE_FILE
        gate = load_gate(gate_file)

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(candidates, gate, date_str)
    (out_dir / f"ashare_earnings_reaction_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {"date": date_str, "gate": gate, "count": len(candidates), "candidates": candidates}
    (out_dir / f"ashare_earnings_reaction_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_earnings_reaction_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
