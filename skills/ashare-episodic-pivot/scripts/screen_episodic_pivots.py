"""A股事件驱动突破（Episodic Pivot）筛选 CLI。

在最近的交易日中扫描：跳空 ≥3%、当日涨幅 ≥4%、量能 ≥2.5 倍、
事件前 20 日区间 ≤20% 的突破日，并按 5 因子评分。

用法：
    python3 skills/ashare-episodic-pivot/scripts/screen_episodic_pivots.py --output-dir reports/
    python3 skills/ashare-episodic-pivot/scripts/screen_episodic_pivots.py \
        --fixture-dir <dir> --meta-file <csv> --output-dir <dir>

输出：reports/ashare_ep_YYYYMMDD.{md,json}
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
import episodic_pivot as ep

_REPO_ROOT = Path(__file__).resolve().parents[3]
_REPO_SCRIPTS = _REPO_ROOT / "scripts"
_ASHARE = _REPO_SCRIPTS / "ashare"
for p in (str(_ASHARE), str(_REPO_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

GATE_STATE_FILE = _REPO_ROOT / "data" / "ashare" / "market_gate.json"
MIN_PRICE, MAX_PRICE, MIN_FLOAT_MV_YI, MIN_TURNOVER = 3.0, 300.0, 20.0, 0.5


def load_gate(gate_file: Path | None) -> dict | None:
    if gate_file and gate_file.exists():
        return json.loads(gate_file.read_text(encoding="utf-8"))
    return None


def scan_bars(
    bars: pd.DataFrame,
    code: str,
    name: str,
    lookback_days: int,
    min_gap: float,
    min_gain: float,
    min_volume: float,
    max_range: float,
) -> list[dict]:
    """扫描最近 lookback_days 个交易日内的 EP 事件。"""
    events: list[dict] = []
    start = max(1, len(bars) - lookback_days)
    for idx in range(start, len(bars)):
        metrics = ep.event_metrics(bars, idx)
        if metrics is None:
            continue
        prior = ep.prior_range_pct(bars, idx, days=20)
        if not ep.is_episodic(metrics, prior, min_gap, min_gain, min_volume, max_range):
            continue
        scored = ep.score_ep(
            metrics["gap_pct"],
            metrics["volume_ratio"] or 0,
            metrics["day_gain_pct"],
            prior,
            metrics["close_location_pct"],
        )
        events.append(
            {
                "code": code,
                "name": name,
                "date": str(pd.Timestamp(bars["date"].iloc[idx]).date()),
                **metrics,
                "prior_range_pct": round(prior, 2),
                **scored,
            }
        )
    return events


def render_markdown(
    cands: list[dict], gate: dict | None, date_str: str, scanned: int, lookback_days: int
) -> str:
    lines = [f"# A股事件驱动突破（EP）报告（{date_str}）", ""]
    if gate:
        lines.append(f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）")
        lines.append("")
    lines += [
        f"扫描 {scanned} 只，命中 {len(cands)} 个 EP 事件（近 {lookback_days} 个交易日）。",
        "",
        "> 判定：跳空≥3%、涨幅≥4%、量比≥2.5、事件前 20 日区间≤20%。",
        "",
        "| 日期 | 代码 | 名称 | 等级 | 总分 | 跳空% | 涨幅% | 量比 | 前区间% | 收盘位置% |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in sorted(cands, key=lambda x: -x["total"]):
        lines.append(
            f"| {c['date']} | {c['code']} | {c['name']} | {c['grade']} | {c['total']} "
            f"| {c['gap_pct']:+.2f} | {c['day_gain_pct']:+.2f} | {c['volume_ratio']:.2f} "
            f"| {c['prior_range_pct']} | {c['close_location_pct']:.1f} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股事件驱动突破（EP）筛选")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--lookback-days", type=int, default=5)
    parser.add_argument("--max-candidates", type=int, default=200)
    parser.add_argument("--min-gap", type=float, default=ep.MIN_GAP_PCT)
    parser.add_argument("--min-gain", type=float, default=ep.MIN_GAIN_PCT)
    parser.add_argument("--min-volume", type=float, default=ep.MIN_VOLUME_RATIO)
    parser.add_argument("--max-range", type=float, default=ep.MAX_PRIOR_RANGE_PCT)
    parser.add_argument(
        "--gate-file", help="市场闸门 JSON；缺省自动找 data/ashare/market_gate.json"
    )
    parser.add_argument("--no-gate", action="store_true")
    parser.add_argument("--fixture-dir", help="离线模式：从该目录读 <code>.csv 日线")
    parser.add_argument("--meta-file", help="离线模式配套：code/name CSV")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    cands: list[dict] = []
    scanned = 0
    if args.fixture_dir:
        meta = pd.read_csv(args.meta_file, dtype={"code": str}) if args.meta_file else None
        for path in sorted(Path(args.fixture_dir).glob("*.csv")):
            if path.stem == "meta":
                continue
            code = path.stem
            name = code
            if meta is not None and code in set(meta["code"]):
                name = str(meta.loc[meta["code"] == code, "name"].iloc[0])
            scanned += 1
            cands.extend(
                scan_bars(
                    pd.read_csv(path),
                    code,
                    name,
                    args.lookback_days,
                    args.min_gap,
                    args.min_gain,
                    args.min_volume,
                    args.max_range,
                )
            )
    else:
        try:
            import akshare  # noqa: F401
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-episodic-pivot/requirements.txt",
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
        df = df.sort_values("turnover_wan", ascending=False).head(args.max_candidates)
        print(f"取样 {len(df)} 只，扫描 EP 事件...", flush=True)
        res = dl.update_bars_cache(list(df["code"]))
        failed = set(res["failed"])
        for _, row in df.iterrows():
            if row["code"] in failed:
                continue
            scanned += 1
            cands.extend(
                scan_bars(
                    dl.get_daily_bars(row["code"]),
                    row["code"],
                    row["name"],
                    args.lookback_days,
                    args.min_gap,
                    args.min_gain,
                    args.min_volume,
                    args.max_range,
                )
            )

    gate = None
    if not args.no_gate:
        gate_file = Path(args.gate_file) if args.gate_file else GATE_STATE_FILE
        gate = load_gate(gate_file)

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(cands, gate, date_str, scanned, args.lookback_days)
    (out_dir / f"ashare_ep_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {
        "date": date_str,
        "scanned": scanned,
        "gate": gate,
        "lookback_days": args.lookback_days,
        "candidates": cands,
    }
    (out_dir / f"ashare_ep_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_ep_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
