"""A股动量突破筛选器：两阶段（快照粗筛 → 日线精筛）。"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

import data_layer as dl


def coarse_filter(snapshot: pd.DataFrame, min_price: float = 3.0, max_price: float = 300.0,
                  min_float_mv_yi: float = 20.0, min_turnover_rate: float = 0.5) -> pd.DataFrame:
    """Stage 1 粗筛：排除 ST/停牌，保留价格/流通市值/换手率达标者。"""
    mask = (
        ~snapshot["name"].astype(str).str.contains("ST", na=False)
        & snapshot["price"].between(min_price, max_price)
        & (snapshot["float_mv_yi"] >= min_float_mv_yi)
        & (snapshot["turnover_rate"] >= min_turnover_rate)
        & (snapshot["volume_lots"].fillna(0) > 0)
    )
    return snapshot[mask].reset_index(drop=True)


def select_stage2(candidates: pd.DataFrame, max_candidates: int) -> tuple[pd.DataFrame, int]:
    """按换手率降序截断候选，返回 (选中df, 截断前总数)。

    截断偏向流动性最好的候选（turnover_rate 降序），
    避免按代码顺序截断造成的板块系统性偏置。
    """
    total = len(candidates)
    df = candidates.sort_values("turnover_rate", ascending=False, na_position="last")
    return df.head(max_candidates).reset_index(drop=True), total


MIN_BARS = 240


def trend_template(bars: pd.DataFrame) -> dict:
    """Minervini Stage 2 简化版趋势模板。bars 按 date 升序。"""
    fail = {"pass": False, "above_ma50_ma150": False, "ma200_rising": False,
            "near_52w_high": False, "above_52w_low_30": False}
    if len(bars) < MIN_BARS:
        return fail
    close = bars["close"]
    ma50 = close.rolling(50).mean().iloc[-1]
    ma150 = close.rolling(150).mean().iloc[-1]
    ma200 = close.rolling(200).mean()
    c = close.iloc[-1]
    year = close.tail(250)
    conds = {
        "above_ma50_ma150": bool(c > ma50 > ma150),
        "ma200_rising": bool(ma200.iloc[-1] > ma200.iloc[-21]),
        "near_52w_high": bool(c >= year.max() * 0.75),
        "above_52w_low_30": bool(c >= year.min() * 1.30),
    }
    conds["pass"] = all(conds.values())
    return conds


def vcp_contraction(bars: pd.DataFrame) -> dict:
    """VCP 简化版：5/10/20 日振幅逐级收敛 + 缩量。"""
    recent = bars.tail(20)
    last_close = recent["close"].iloc[-1]

    def window_range(n: int) -> float:
        w = recent.tail(n)
        return float((w["high"].max() - w["low"].min()) / last_close * 100)

    r5, r10, r20 = window_range(5), window_range(10), window_range(20)
    v5 = float(recent["volume_lots"].tail(5).mean())
    v20 = float(recent["volume_lots"].mean())
    return {"range_5d": r5, "range_10d": r10, "range_20d": r20,
            "contracting": bool(r5 < r10 < r20), "volume_drying": bool(v5 < v20)}


def pivot_info(bars: pd.DataFrame) -> dict:
    pivot = float(bars["high"].tail(20).max())
    c = float(bars["close"].iloc[-1])
    dist = (pivot - c) / pivot * 100
    return {"pivot": pivot, "distance_to_pivot_pct": float(dist), "near_pivot": bool(dist <= 5.0)}


def grade(trend: dict, contraction: dict, pivot: dict) -> str | None:
    if not trend.get("pass"):
        return None
    misses = [not contraction.get("contracting"), not contraction.get("volume_drying"),
              not pivot.get("near_pivot")].count(True)
    return {0: "A", 1: "B", 2: "C"}.get(misses)


def _fmt(v, spec: str = ".2f") -> str:
    return format(v, spec) if v is not None else "-"


def write_report(candidates: list[dict], output_dir: Path, date_str: str):
    md_path = output_dir / f"ashare_momentum_{date_str}.md"
    json_path = output_dir / f"ashare_momentum_{date_str}.json"
    output_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# A 股动量突破筛选报告（{date_str}）",
        "",
        f"入选 {len(candidates)} 只（趋势模板通过，按评级与距 pivot 幅度排序）",
        "",
        "| 代码 | 名称 | 现价 | 涨跌幅% | 收缩比(5/20日) | pivot | 距pivot% | 评级 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for c in candidates:
        ratio = f"{c['range_5d']:.1f}/{c['range_20d']:.1f}"
        lines.append(f"| {c['code']} | {c['name']} | {_fmt(c.get('price'))} "
                     f"| {_fmt(c.get('change_pct'), '+.2f')} "
                     f"| {ratio} | {c['pivot']:.2f} | {c['distance_to_pivot_pct']:.1f} | {c['grade']} |")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    payload = {"date": date_str, "count": len(candidates), "candidates": candidates}
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return md_path, json_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股动量突破筛选（趋势模板+波动收缩）")
    parser.add_argument("--refresh-snapshot", action="store_true", help="强制刷新当日快照")
    parser.add_argument("--min-turnover-rate", type=float, default=0.5)
    parser.add_argument("--min-float-mv-yi", type=float, default=20.0)
    parser.add_argument("--max-candidates", type=int, default=400, help="Stage 2 候选上限")
    parser.add_argument("--codes", nargs="*", help="调试用：只跑指定代码（如 600519 002194）")
    parser.add_argument("--bar-source", choices=["auto", "em", "tx"], default="auto",
                        help="日线数据源：auto=东财失败自动切腾讯（默认），em=仅东财，tx=仅腾讯")
    parser.add_argument("--output-dir", default="reports")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    if args.codes:
        candidates = pd.DataFrame({"code": args.codes,
                                   "name": args.codes, "price": [None] * len(args.codes),
                                   "change_pct": [None] * len(args.codes)})
    else:
        snapshot = dl.get_snapshot(refresh=args.refresh_snapshot)
        if snapshot.empty:
            print("错误: 快照为空，无法粗筛", file=sys.stderr)
            return 1
        candidates = coarse_filter(
            snapshot, min_turnover_rate=args.min_turnover_rate,
            min_float_mv_yi=args.min_float_mv_yi)
        candidates, total = select_stage2(candidates, args.max_candidates)
        print(f"Stage 1 完成: 粗筛 {total} 只，按换手率取前 {len(candidates)} 只进入 Stage 2...")
    codes = list(candidates["code"])
    if args.codes:
        print(f"Stage 1 完成: {len(codes)} 只进入 Stage 2，开始拉取日线...")
    result = dl.update_bars_cache(codes, source=args.bar_source)
    print(f"日线更新: 成功 {result['ok']}，失败 {len(result['failed'])}")

    picks = []
    failed_codes = set(result["failed"])
    for _, row in candidates.iterrows():
        if row["code"] in failed_codes:
            continue
        bars = dl.get_daily_bars(row["code"], source=args.bar_source)
        trend = trend_template(bars)
        if not trend["pass"]:
            continue
        contraction = vcp_contraction(bars)
        pivot = pivot_info(bars)
        g = grade(trend, contraction, pivot)
        if g is None:
            continue
        picks.append({"code": row["code"], "name": row["name"],
                      "price": row.get("price"), "change_pct": row.get("change_pct"),
                      "grade": g, "trend": trend, **contraction, **pivot})
    picks.sort(key=lambda c: (c["grade"], c["distance_to_pivot_pct"]))
    date_str = datetime.now().strftime("%Y%m%d")
    md_path, json_path = write_report(picks, Path(args.output_dir), date_str)
    print(f"\n入选 {len(picks)} 只 | 报告: {md_path} / {json_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
