"""去重自相关重算 + 评分-超额单调性分析（建议 #4 / #5）。

只读现有信号事件明细 CSV（run.py 产出），不重跑回测：
1. 去重：同一 (code, source) 在 gap 个交易日内的连续命中视为同一簇，只保留簇首，
   重算各持有期收益/超额/t 值 —— 检验"信号有 edge"结论在非独立样本下去重后是否仍成立。
2. 评分分桶：按 score 分位数切桶，看 T+20 超额是否随评分单调 —— 校准 A/B/C 切点。

用法：
    python3 scripts/ashare/backtest/dedup_analysis.py \
        --events data/ashare/backtest/signal_events_20261204.csv \
        --gap 10 --output-dir reports/
"""

from __future__ import annotations

import argparse
import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stats  # noqa: E402

SOURCES = ("momentum", "stockbee", "vcp")
SOURCE_NAME = {"momentum": "动量筛选", "stockbee": "Stockbee 信号", "vcp": "VCP 筛选"}
HORIZONS = stats.HORIZONS


def dedup_clusters(df: pd.DataFrame, gap: int = 10) -> pd.DataFrame:
    """同一 (code, source) 内，与上一保留事件的 bar 间隔 ≤ gap 的命中视为同簇，只留簇首。"""
    keep_idx: list[int] = []
    for (_, _), grp in df.groupby(["code", "source"], sort=False):
        grp = grp.sort_values("idx")
        last_kept = None
        for row_idx, row in grp.iterrows():
            if last_kept is None or row["idx"] - last_kept > gap:
                keep_idx.append(row_idx)
                last_kept = row["idx"]
    return df.loc[keep_idx].sort_index()


def score_buckets(df: pd.DataFrame, source: str, n_buckets: int = 5) -> list[dict]:
    """按 score 分位数切桶，统计每桶 T+20 超额。score 缺失的源返回空。"""
    sub = df[(df["source"] == source) & df["score"].notna()].copy()
    if len(sub) < n_buckets * 10:
        return []
    sub["bucket"] = pd.qcut(sub["score"], n_buckets, labels=False, duplicates="drop")
    out: list[dict] = []
    for b, grp in sub.groupby("bucket"):
        exc = grp["excess20"].dropna()
        out.append(
            {
                "bucket": int(b),
                "n": len(grp),
                "score_min": round(float(grp["score"].min()), 1),
                "score_max": round(float(grp["score"].max()), 1),
                "mean_excess": round(float(exc.mean()), 2) if len(exc) else None,
                "median_excess": round(float(exc.median()), 2) if len(exc) else None,
                "excess_win_rate": round(float((exc > 0).mean()) * 100, 1) if len(exc) else None,
            }
        )
    return out


def _summary_rows(df: pd.DataFrame, source: str) -> list[dict]:
    """复用 stats.summarize 的口径，对 DataFrame 形式的子集算各 horizon 统计。"""
    evs = df[df["source"] == source].to_dict("records")
    block = stats.summarize(evs, (source,))[source]
    return [block[f"h{h}"] for h in HORIZONS]


def render_markdown(
    full: pd.DataFrame,
    dedup: pd.DataFrame,
    gap: int,
    buckets_map: dict,
) -> str:
    lines = [
        "# A股信号源 去重自相关重算 + 评分单调性分析",
        "",
        f"> 输入：{len(full)} 条原始事件｜去重（同股同源 {gap} 个交易日内只留首次命中）后 {len(dedup)} 条",
        "> 目的：检验原结论在非独立样本去重后是否仍成立；按评分分桶看超额单调性，校准 A/B/C 切点。",
        "",
        "## 一、去重前后对比（T+20）",
        "",
        "| 信号源 | 口径 | 样本数 | 平均超额% | 超额中位% | 超胜率% | t值 | p值 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    t_rows: dict = {}
    for src in SOURCES:
        for label, df in (("原始", full), ("去重", dedup)):
            h = _summary_rows(df, src)[-1]  # T+20
            t_rows[(src, label)] = h
            lines.append(
                f"| {SOURCE_NAME[src]} | {label} | {h['n']} | {h['mean_excess']} "
                f"| {h['median_excess']} | {h['excess_win_rate']} | {h['t_excess']} | {h['p_excess']} |"
            )
    lines.append("")

    lines += [
        "## 二、去重后各持有期（完整口径）",
        "",
        "| 信号源 | 持有期 | 样本数 | 平均收益% | 平均超额% | 超胜率% | t值 | p值 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for src in SOURCES:
        rows = _summary_rows(dedup, src)
        for h, row in zip(HORIZONS, rows):
            lines.append(
                f"| {SOURCE_NAME[src]} | T+{h} | {row['n']} | {row['mean']} "
                f"| {row['mean_excess']} | {row['excess_win_rate']} | {row['t_excess']} | {row['p_excess']} |"
            )
    lines.append("")

    lines += [
        "## 三、评分分桶（T+20 超额，校准 A/B/C 切点）",
        "",
        "> 按 score 五分位切桶。若超额随桶位单调上升，评分有效、可按分位数重新定级；",
        "> 若不单调，说明评分维度与实际收益脱节，现有 A/B/C 切点不可用。",
        "> 注：动量源未记录 score（只有 grade），仅 Stockbee / VCP 可分桶。",
        "",
    ]
    for src, buckets in buckets_map.items():
        if not buckets:
            lines.append(f"### {SOURCE_NAME[src]}：score 缺失或样本不足，无法分桶\n")
            continue
        lines += [
            f"### {SOURCE_NAME[src]}",
            "",
            "| 桶 | score 区间 | 样本数 | 平均超额% | 超额中位% | 超胜率% |",
            "|---|---|---|---|---|---|",
        ]
        for b in buckets:
            lines.append(
                f"| {b['bucket'] + 1} | {b['score_min']} ~ {b['score_max']} | {b['n']} "
                f"| {b['mean_excess']} | {b['median_excess']} | {b['excess_win_rate']} |"
            )
        means = [b["mean_excess"] for b in buckets if b["mean_excess"] is not None]
        mono = all(a <= b for a, b in zip(means, means[1:]))
        lines += ["", f"**单调性**：{'✅ 单调递增' if mono else '❌ 非单调'}（按平均超额）", ""]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="信号事件去重自相关重算 + 评分单调性分析")
    parser.add_argument("--events", help="信号事件 CSV；缺省取 data/ashare/backtest/ 下最新")
    parser.add_argument("--gap", type=int, default=10, help="同股同源多少交易日内视为同一簇（默认 10）")
    parser.add_argument("--buckets", type=int, default=5)
    parser.add_argument("--output-dir", default="reports")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    events_path = args.events
    if not events_path:
        candidates = sorted(glob.glob("data/ashare/backtest/signal_events_*.csv"))
        if not candidates:
            print("错误: 找不到信号事件 CSV，请先运行 run.py", file=sys.stderr)
            return 1
        events_path = candidates[-1]

    df = pd.read_csv(events_path, dtype={"code": str})
    # 空 score 列会被读成全 NaN 的 float 列，属正常（动量源无评分）
    for col in ("idx", "score") + tuple(f"{p}{h}" for p in ("fwd", "excess") for h in HORIZONS):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.sort_values(["code", "source", "idx"]).reset_index(drop=True)
    print(f"载入 {len(df)} 条事件 ← {events_path}")

    dedup = dedup_clusters(df, gap=args.gap)
    print(f"去重（gap={args.gap} 交易日）后 {len(dedup)} 条")

    buckets_map = {src: score_buckets(dedup, src, args.buckets) for src in SOURCES}

    md = render_markdown(df, dedup, args.gap, buckets_map)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    date_str = pd.Timestamp.now().strftime("%Y%m%d")
    md_path = out_dir / f"ashare_signal_dedup_{date_str}.md"
    md_path.write_text(md, encoding="utf-8")
    json_path = out_dir / f"ashare_signal_dedup_{date_str}.json"
    json_path.write_text(
        json.dumps(
            {"gap": args.gap, "buckets": buckets_map},
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"报告: {md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
