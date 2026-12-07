"""A股 PEAD-lite 筛选 CLI：财报公告事件 → 反应日过滤 → 阶段状态机与评分。

用法：
    # 在线模式（默认回看 45 个自然日内的定期报告公告）
    python3 skills/ashare-pead-lite/scripts/screen_pead.py --output-dir reports/

    # 离线 fixture
    python3 skills/ashare-pead-lite/scripts/screen_pead.py \
        --fixture-dir <dir> --output-dir <dir>

输出：reports/ashare_pead_YYYYMMDD.{md,json}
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
import pead_math as pm

_REPO_ROOT = Path(__file__).resolve().parents[3]
_REPO_SCRIPTS = _REPO_ROOT / "scripts"
_ASHARE = _REPO_SCRIPTS / "ashare"
for p in (str(_ASHARE), str(_REPO_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

GATE_STATE_FILE = _REPO_ROOT / "data" / "ashare" / "market_gate.json"
MIN_PRICE, MAX_PRICE, MIN_FLOAT_MV_YI, MIN_TURNOVER = 3.0, 300.0, 30.0, 0.5
_REPORT_PERIODS = ((12, 31, 120), (9, 30, 31), (6, 30, 62), (3, 31, 30))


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
    """yjbb → {code: {name, profit_yoy, revenue_yoy, announce_date}}，公告日缺失剔除。"""
    if df is None or df.empty:
        return {}
    out: dict[str, dict] = {}
    for _, row in df.iterrows():
        code = str(row.get("股票代码", "")).strip()
        announce = str(row.get("最新公告日期", "")).strip()
        if not code or not announce or announce == "nan":
            continue
        try:
            profit_yoy = round(float(row.get("净利润-同比增长")), 2)
        except (TypeError, ValueError):
            profit_yoy = None
        out[code] = {
            "name": str(row.get("股票简称", "")),
            "profit_yoy": profit_yoy,
            "revenue_yoy": row.get("营业总收入-同比增长"),
            "announce_date": announce,
        }
    return out


def within_lookback(announce: str, today: str, days: int) -> bool:
    try:
        a = pd.Timestamp(announce)
    except (TypeError, ValueError):
        return False
    t = pd.Timestamp(today)
    return pd.Timedelta(0) <= (t - a) <= pd.Timedelta(days=days)


def evaluate_event(event: dict, bars: pd.DataFrame) -> dict | None:
    info = pm.discover_events(bars, event["announce_date"])
    if info is None:
        return None
    scored = pm.score_event(
        surprise_yoy=event["profit_yoy"],
        day_gain=info["reaction"]["day_gain"],
        volume_ratio=info["reaction"]["volume_ratio"],
        drift_gain=info["drift_gain"],
        above_reaction_close=info["above_reaction_close"],
        stage=info["stage"],
    )
    return {**info, "scores": scored["scores"], "total": scored["total"], "grade": scored["grade"]}


def render_markdown(
    cands: list[dict], gate: dict | None, date_str: str, scanned: int, report_date: str
) -> str:
    lines = [f"# A股 PEAD-lite 报告（{date_str}）", ""]
    if gate:
        lines.append(f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）")
        lines.append("")
    lines += [
        f"财报期 {report_date}；扫描 {scanned} 只公告事件，入选 {len(cands)} 只。",
        "",
        "> 事件日 = 公告日后首个交易日；反应收益 ∈ [1%, 13%]。EXPIRED 仅作记录，不作为入场信号。",
        "",
        "| 代码 | 名称 | 公告日 | 阶段 | 总分 | 等级 | 净利同比% | 反应% | 量比 | 漂移% |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in cands:
        vol = c["reaction"]["volume_ratio"]
        drift = c["drift_gain"]
        drift_str = f"{drift * 100:+.2f}" if drift is not None else "-"
        vol_str = f"{vol}" if vol is not None else "-"
        lines.append(
            f"| {c['code']} | {c['name']} | {c['announce_date']} | {c['stage']} "
            f"| {c['total']} | {c['grade']} | {c['profit_yoy']:.2f} "
            f"| {c['reaction']['day_gain'] * 100:+.2f} | {vol_str} | {drift_str} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股 PEAD-lite（财报公告事件 + 反应 + 漂移）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--lookback-days", type=int, default=45)
    parser.add_argument("--min-surprise", type=float, default=20.0, help="净利同比下限%")
    parser.add_argument("--min-reaction", type=float, default=0.01)
    parser.add_argument("--max-reaction", type=float, default=0.13)
    parser.add_argument("--max-candidates", type=int, default=300)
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
    report_date = latest_report_date(today)
    candidates: list[dict] = []
    scanned = 0

    if args.fixture_dir:
        fix = Path(args.fixture_dir)
        events = parse_events(pd.read_csv(fix / "fundamentals.csv", dtype={"股票代码": str}))
        snapshot = pd.read_csv(fix / "snapshot.csv", dtype={"code": str})
        for _, row in snapshot.iterrows():
            code = row["code"]
            ev = events.get(code)
            if not ev:
                continue
            bars_path = fix / "bars" / f"{code}.csv"
            if not bars_path.exists():
                continue
            scanned += 1
            info = evaluate_event(ev, pd.read_csv(bars_path))
            if info is None:
                continue
            if not (args.min_reaction <= info["reaction"]["day_gain"] <= args.max_reaction):
                continue
            candidates.append({**_base(code, ev), **info})
    else:
        try:
            import akshare as ak  # noqa: F401
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-pead-lite/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        import data_layer as dl

        try:
            raw = ak.stock_yjbb_em(date=report_date)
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
            if (ev["profit_yoy"] or 0) >= args.min_surprise
            and within_lookback(ev["announce_date"], today, args.lookback_days)
            and code in snap.index
        ]
        pool = pool[: args.max_candidates]
        print(f"公告事件 {len(pool)} 只，补日线并评估...", flush=True)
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
            scanned += 1
            info = evaluate_event(ev, dl.get_daily_bars(code))
            if info is None:
                continue
            if not (args.min_reaction <= info["reaction"]["day_gain"] <= args.max_reaction):
                continue
            candidates.append({**_base(code, ev), **info})

    candidates.sort(key=lambda c: -c["total"])
    gate = None
    if not args.no_gate:
        gate_file = Path(args.gate_file) if args.gate_file else GATE_STATE_FILE
        gate = load_gate(gate_file)

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(candidates, gate, date_str, scanned, report_date)
    (out_dir / f"ashare_pead_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {
        "date": date_str,
        "report_date": report_date,
        "gate": gate,
        "scanned": scanned,
        "candidates": candidates,
    }
    (out_dir / f"ashare_pead_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_pead_{date_str}.md/json")
    return 0


def _base(code: str, ev: dict) -> dict:
    return {
        "code": code,
        "name": ev.get("name", code),
        "profit_yoy": ev.get("profit_yoy"),
        "revenue_yoy": ev.get("revenue_yoy"),
        "announce_date": ev.get("announce_date"),
    }


if __name__ == "__main__":
    sys.exit(main())
