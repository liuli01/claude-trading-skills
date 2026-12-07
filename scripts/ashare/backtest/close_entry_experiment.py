"""收盘价入场对照实验（前视偏差上限参考）。

默认回测入场 = 信号次日开盘价（可执行的悲观假设）。
本实验改为"信号日收盘价入场"（存在前视偏差：收盘价在当日收盘后才确定，
实盘无法按收盘价成交），仅用于回答一个问题：若能在信号当日收盘就买到，
Stockbee 的 T+1 负期望能否翻转？结论仅作上限参考，不可当可执行策略。

用法：
    python3 scripts/ashare/backtest/close_entry_experiment.py \
        --events data/ashare/backtest/signal_events_20261204.csv --output-dir reports/
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stats  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = REPO_ROOT / "data" / "ashare" / "backtest" / "hs300"
SOURCES = ("momentum", "stockbee", "vcp")
SOURCE_NAME = {"momentum": "动量筛选", "stockbee": "Stockbee 信号", "vcp": "VCP 筛选"}
HORIZONS = stats.HORIZONS


def _load_bars() -> dict[str, pd.DataFrame]:
    bars_map: dict = {}
    for p in (DATA_DIR / "bars").glob("*.csv"):
        df = pd.read_csv(p)
        df["date"] = pd.to_datetime(df["date"])
        bars_map[p.stem] = df.sort_values("date").reset_index(drop=True)
    return bars_map


def _dedup(events: pd.DataFrame, gap: int = 10) -> pd.DataFrame:
    keep_idx: list[int] = []
    for (_, _), grp in events.groupby(["code", "source"], sort=False):
        grp = grp.sort_values("idx")
        last = None
        for row_idx, row in grp.iterrows():
            if last is None or row["idx"] - last > gap:
                keep_idx.append(row_idx)
                last = row["idx"]
    return events.loc[keep_idx].sort_index()


def _run(events: pd.DataFrame, bars_map: dict, entry: str) -> dict:
    """对给定 entry 口径，算去重后各源×各 horizon 的平均超额与显著性。"""
    all_fwd = {code: stats.forward_returns_series(bars, entry=entry) for code, bars in bars_map.items()}
    bench = stats.compute_benchmark(all_fwd)
    evs = events.to_dict("records")
    evs = stats.attach_returns(evs, all_fwd, bench)
    out: dict = {}
    for src in SOURCES:
        src_evs = [e for e in evs if e["source"] == src]
        block: dict = {}
        for h in HORIZONS:
            exc = [e[f"excess{h}"] for e in src_evs]
            exc = [v for v in exc if not (isinstance(v, float) and np.isnan(v))]
            if len(exc) < 2:
                block[f"h{h}"] = {"n": len(exc), "mean_excess": None, "t": None, "p": None}
                continue
            t, p = stats.t_test(exc)
            block[f"h{h}"] = {
                "n": len(exc),
                "mean_excess": round(float(np.mean(exc)), 2),
                "median_excess": round(float(np.median(exc)), 2),
                "t": round(t, 2) if t is not None else None,
                "p": round(p, 4) if p is not None else None,
            }
        out[src] = block
    return out


def render_markdown(open_res: dict, close_res: dict, meta: dict) -> str:
    lines = [
        "# A股信号源 收盘价入场对照实验（前视偏差上限参考）",
        "",
        f"> 区间：{meta['start']} ~ {meta['end']}｜股票池：沪深300（{meta['n_stocks']} 只）｜去重后独立样本",
        "> ⚠️「收盘价入场」存在**前视偏差**（收盘价在收盘后才确定，实盘无法成交），仅作上限参考，不可当可执行策略。",
        "",
        "## 各持有期平均超额（去重后，%）",
        "",
        "| 信号源 | 持有期 | 次日开盘入场 | 收盘价入场 | 差值 |",
        "|---|---|---|---|---|",
    ]
    for src in SOURCES:
        for h in HORIZONS:
            o = open_res[src][f"h{h}"]
            c = close_res[src][f"h{h}"]
            o_mean = o["mean_excess"]
            c_mean = c["mean_excess"]
            diff = round(c_mean - o_mean, 2) if (o_mean is not None and c_mean is not None) else None
            lines.append(
                f"| {SOURCE_NAME[src]} | T+{h} | {o_mean if o_mean is not None else '-'} "
                f"| {c_mean if c_mean is not None else '-'} | {diff if diff is not None else '-'} |"
            )
    lines += ["", "## 收盘价入场下的显著性（去重后）", "",
              "| 信号源 | 持有期 | 样本数 | 平均超额% | 超额中位% | t值 | p值 |",
              "|---|---|---|---|---|---|---|"]
    for src in SOURCES:
        for h in HORIZONS:
            c = close_res[src][f"h{h}"]
            lines.append(
                f"| {SOURCE_NAME[src]} | T+{h} | {c['n']} | {c['mean_excess'] if c['mean_excess'] is not None else '-'} "
                f"| {c['median_excess'] if c['median_excess'] is not None else '-'} "
                f"| {c['t'] if c['t'] is not None else '-'} | {c['p'] if c['p'] is not None else '-'} |"
            )
    lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="收盘价入场对照实验（前视偏差上限参考）")
    parser.add_argument("--events", help="信号事件 CSV")
    parser.add_argument("--gap", type=int, default=10)
    parser.add_argument("--output-dir", default="reports")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    events_path = args.events
    if not events_path:
        import glob

        candidates = sorted(glob.glob("data/ashare/backtest/signal_events_*.csv"))
        if not candidates:
            print("错误: 找不到信号事件 CSV", file=sys.stderr)
            return 1
        events_path = candidates[-1]

    df = pd.read_csv(events_path, dtype={"code": str})
    for col in ("idx",) + tuple(f"{p}{h}" for p in ("fwd", "excess") for h in HORIZONS):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.sort_values(["code", "source", "idx"]).reset_index(drop=True)

    bars_map = _load_bars()
    print(f"载入 {len(bars_map)} 只个股日线，{len(df)} 条事件")

    dedup = _dedup(df, gap=args.gap)
    print(f"去重（gap={args.gap}）后 {len(dedup)} 条")

    open_res = _run(dedup, bars_map, entry="next_open")
    close_res = _run(dedup, bars_map, entry="close")

    all_dates = pd.concat([b["date"] for b in bars_map.values()])
    meta = {
        "start": str(all_dates.min().date()),
        "end": str(all_dates.max().date()),
        "n_stocks": len(bars_map),
    }
    md = render_markdown(open_res, close_res, meta)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / f"ashare_close_entry_experiment_{pd.Timestamp.now():%Y%m%d}.md"
    md_path.write_text(md, encoding="utf-8")
    print(f"报告: {md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
