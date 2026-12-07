"""主入口：编排 拉数据 → 逐日重放 → 收益/基准/显著性 → 中文报告。

用法：
    python3 scripts/ashare/backtest/run.py --years 3 --output-dir reports/
    python3 scripts/ashare/backtest/run.py --skip-fetch --output-dir reports/   # 复用缓存
    python3 scripts/ashare/backtest/run.py --codes 600519 000001 --skip-fetch   # 调试用小样本
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch  # noqa: E402
import replay  # noqa: E402
import report  # noqa: E402
import stats  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = fetch.CACHE_DIR
EVENTS_DIR = REPO_ROOT / "data" / "ashare" / "backtest"

SOURCES = ("momentum", "stockbee", "vcp")


def _read_bars(code: str) -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / "bars" / f"{code}.csv")
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").reset_index(drop=True)


def load_inputs(codes: list[str] | None) -> tuple[dict, pd.DataFrame, pd.Series]:
    universe = pd.read_csv(DATA_DIR / "universe.csv", dtype={"code": str})
    if codes:
        universe = universe[universe["code"].isin(codes)].reset_index(drop=True)
    bars_map: dict = {}
    for _, row in universe.iterrows():
        p = DATA_DIR / "bars" / f"{row['code']}.csv"
        if p.exists():
            bars_map[row["code"]] = _read_bars(row["code"])
    bench = pd.read_csv(DATA_DIR / "_benchmark.csv")
    bench["date"] = pd.to_datetime(bench["date"])
    bench_close = bench.set_index("date")["close"].sort_index()
    return bars_map, universe, bench_close


def _limit_up_share(events: list[dict], bars_map: dict) -> dict:
    """统计各源"次日一字涨停（不可买）"占比。"""
    out: dict = {}
    for src in SOURCES:
        evs = [e for e in events if e["source"] == src]
        total = len(evs)
        count = 0
        for e in evs:
            bars = bars_map.get(e["code"])
            if bars is None:
                continue
            idx = e["idx"] + 1
            if idx >= len(bars):
                continue
            o = bars["open"].iloc[idx]
            h = bars["high"].iloc[idx]
            l = bars["low"].iloc[idx]
            c = bars["close"].iloc[idx]
            prev = bars["close"].iloc[e["idx"]]
            if prev <= 0:
                continue
            if o == h == l == c:
                limit = 0.20 if e["code"].startswith(("300", "301", "688")) else 0.10
                if o / prev - 1 >= limit - 0.005:
                    count += 1
        out[src] = {
            "count": count,
            "total": total,
            "pct": round(count / total * 100, 1) if total else 0.0,
        }
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股信号源历史回测（沪深300×3年，逐日重放）")
    parser.add_argument("--years", type=float, default=3.0)
    parser.add_argument("--source", choices=["tx", "em"], default="tx")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--skip-fetch", action="store_true", help="复用缓存，不重新拉数据")
    parser.add_argument("--codes", nargs="*", help="调试用：只跑指定代码")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    if not args.skip_fetch:
        fetch.main(["--years", str(args.years), "--source", args.source])

    bars_map, universe, bench_close = load_inputs(args.codes)
    if not bars_map:
        print("错误: 没有可用的个股缓存，请先运行 fetch", file=sys.stderr)
        return 1
    print(f"载入 {len(bars_map)} 只个股，基准 {len(bench_close)} 根")

    print("预计算 RS 分位...", flush=True)
    rs_map = replay.compute_rs_map(bars_map, bench_close)

    print("逐日重放三源信号...", flush=True)
    events: list[dict] = []
    for _, row in universe.iterrows():
        code = row["code"]
        if code not in bars_map:
            continue
        events.extend(replay.evaluate_stock(code, row["name"], bars_map[code], rs_map))
    print(f"信号事件: {len(events)} 条")

    print("计算 forward 收益与等权基准...", flush=True)
    all_fwd = {code: stats.forward_returns_series(bars) for code, bars in bars_map.items()}
    bench = stats.compute_benchmark(all_fwd)
    events = stats.attach_returns(events, all_fwd, bench)

    summary = stats.summarize(events, SOURCES)
    grade_strat = stats.stratify(events, "grade", SOURCES)
    year_strat = stats.stratify(events, "year", SOURCES)
    limit_up = _limit_up_share(events, bars_map)

    all_dates = pd.concat([b["date"] for b in bars_map.values()])
    meta = {
        "date": pd.Timestamp.now().strftime("%Y-%m-%d"),
        "pool": f"沪深300（{len(bars_map)} 只，今日成分）",
        "start": str(all_dates.min().date()),
        "end": str(all_dates.max().date()),
        "friction": f"{stats.FRICTION*100:.2f}%",
    }

    EVENTS_DIR.mkdir(parents=True, exist_ok=True)
    ev_df = pd.DataFrame(events)
    ev_csv = EVENTS_DIR / f"signal_events_{pd.Timestamp.now():%Y%m%d}.csv"
    ev_df.to_csv(ev_csv, index=False, encoding="utf-8-sig")

    out_dir = Path(args.output_dir)
    md_path, json_path = report.save_reports(
        out_dir, pd.Timestamp.now().strftime("%Y%m%d"),
        summary, grade_strat, year_strat, meta, limit_up,
    )
    print(f"\n报告: {md_path}")
    print(f"明细: {ev_csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
