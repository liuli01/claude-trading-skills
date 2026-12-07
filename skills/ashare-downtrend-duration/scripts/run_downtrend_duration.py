#!/usr/bin/env python3
"""A股下跌时长分析 CLI：统计回调持续天数分布（按市值分层分组）。

用法：
    # 在线模式：扫描日线缓存（--codes 指定，或快照粗筛前 --max-candidates 只）
    python3 skills/ashare-downtrend-duration/scripts/run_downtrend_duration.py \
        --output-dir reports/ --max-candidates 200

    # 离线冒烟
    python3 skills/ashare-downtrend-duration/scripts/run_downtrend_duration.py \
        --fixture-dir <dir> --meta-file <csv> --output-dir <dir>

输出：reports/ashare_downtrend_YYYYMMDD.{md,json,html}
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
import analyze_downtrends as ad

_REPO_SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
_ASHARE = _REPO_SCRIPTS / "ashare"
for p in (str(_ASHARE), str(_REPO_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)


def _histogram_html(overall: dict, by_tier: dict, date_str: str) -> str:
    """纯 SVG 直方图（无第三方依赖）：各层级的下跌时长中位数对比。"""
    tiers = list(by_tier.keys()) or ["overall"]
    stats = {**by_tier} if by_tier else {"overall": overall}
    max_med = max((s.get("median_duration_days", 0) for s in stats.values()), default=1) or 1
    bars = []
    for i, tier in enumerate(tiers):
        med = stats[tier].get("median_duration_days", 0)
        total = stats[tier].get("total_downtrends", 0)
        width = int(med / max_med * 320)
        y = 40 + i * 40
        bars.append(
            f'<text x="10" y="{y + 15}" font-size="13">{tier}（{total}段）</text>'
            f'<rect x="130" y="{y}" width="{width}" height="24" fill="#4a7ebb"/>'
            f'<text x="{140 + width}" y="{y + 17}" font-size="13">{med} 交易日</text>'
        )
    svg = (
        f'<svg width="560" height="{60 + 40 * len(tiers)}" '
        f'xmlns="http://www.w3.org/2000/svg">' + "".join(bars) + "</svg>"
    )
    return (
        f"<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>A股下跌时长分布 {date_str}</title></head><body>"
        f"<h2>A股下跌时长中位数（按市值分层）— {date_str}</h2>{svg}"
        f"<p>峰→谷下跌段定义：深度≥5%、持续≥3个交易日（滚动窗口20日）。</p>"
        f"</body></html>"
    )


def _render_markdown(
    overall: dict, by_tier: dict, date_str: str, downtrends: list[dict], max_rows: int = 30
) -> str:
    lines = [
        f"# A股下跌时长分析（{date_str}）",
        "",
        "> 下跌段定义：滚动窗口(20日)局部峰→其后最深谷，深度≥5%、持续≥3个交易日。",
        "",
        f"## 总体（共 {overall['total_downtrends']} 段）",
        "",
        "| 中位数 | 均值 | P25 | P75 | P90 |",
        "|---|---|---|---|---|",
        f"| {overall['median_duration_days']} 日 | {overall['mean_duration_days']} 日 "
        f"| {overall['p25_duration_days']} | {overall['p75_duration_days']} "
        f"| {overall['p90_duration_days']} |",
        "",
        "## 按市值分层",
        "",
        "| 层级 | 段数 | 中位数 | 均值 | P25 | P75 | P90 |",
        "|---|---|---|---|---|---|---|",
    ]
    for tier, s in by_tier.items():
        lines.append(
            f"| {tier} | {s['total_downtrends']} | {s['median_duration_days']} 日 "
            f"| {s['mean_duration_days']} | {s['p25_duration_days']} "
            f"| {s['p75_duration_days']} | {s['p90_duration_days']} |"
        )
    lines += [
        "",
        "## 下跌段明细（按深度排序，前 30 条）",
        "",
        "| 代码 | 层级 | 峰日 | 谷日 | 深度% | 持续(交易日) |",
        "|---|---|---|---|---|---|",
    ]
    for d in sorted(downtrends, key=lambda x: x["depth_pct"])[:max_rows]:
        lines.append(
            f"| {d['code']} | {d['tier']} | {d['peak_date']} | {d['trough_date']} "
            f"| {d['depth_pct']} | {d['duration_days']} |"
        )
    return "\n".join(lines) + "\n"


def _analyze_bars(code: str, bars: pd.DataFrame, tier: str) -> list[dict]:
    peaks, troughs = ad.detect_peaks_troughs(bars)
    dts = ad.find_downtrends(bars, peaks, troughs)
    for d in dts:
        d["code"] = code
        d["tier"] = tier
    return dts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股下跌时长分析（峰谷下跌段统计，按市值分层）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument(
        "--max-candidates", type=int, default=200, help="在线模式：快照粗筛后按换手率取样上限"
    )
    parser.add_argument("--codes", nargs="*", help="调试用：只分析指定代码")
    parser.add_argument("--fixture-dir", help="离线模式：从该目录读 <code>.csv 日线")
    parser.add_argument("--meta-file", help="离线模式配套：code/name/float_mv_yi 元数据 CSV")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    downtrends: list[dict] = []
    if args.fixture_dir:
        meta = pd.read_csv(args.meta_file, dtype={"code": str}) if args.meta_file else None
        for path in sorted(Path(args.fixture_dir).glob("*.csv")):
            bars = pd.read_csv(path, dtype={"date": str})
            tier = "unknown"
            if meta is not None and path.stem in set(meta["code"]):
                tier = ad.market_cap_tier(
                    float(meta.loc[meta["code"] == path.stem, "float_mv_yi"].iloc[0])
                )
            downtrends.extend(_analyze_bars(path.stem, bars, tier))
    else:
        try:
            import akshare  # noqa: F401  # data_layer 运行依赖，显式探针
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-downtrend-duration/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        import data_layer as dl
        import screen_momentum as sm

        if args.codes:
            candidates = pd.DataFrame(
                {"code": args.codes, "name": args.codes, "float_mv_yi": [None] * len(args.codes)}
            )
        else:
            snapshot = dl.get_snapshot()
            if snapshot.empty:
                print("错误: 快照为空", file=sys.stderr)
                return 1
            candidates = sm.coarse_filter(snapshot)
            candidates, _total = sm.select_stage2(candidates, args.max_candidates)
            print(f"取样 {len(candidates)} 只（共 {_total} 只粗筛通过）...")
        code_list = list(candidates["code"])
        result = dl.update_bars_cache(code_list)
        for _, row in candidates.iterrows():
            if row["code"] in set(result["failed"]):
                continue
            bars = dl.get_daily_bars(row["code"])
            tier = ad.market_cap_tier(row.get("float_mv_yi"))
            downtrends.extend(_analyze_bars(row["code"], bars, tier))

    if not downtrends:
        print("警告: 未检测到符合条件的下跌段", file=sys.stderr)

    overall = ad.compute_statistics(downtrends)
    by_tier = ad.group_statistics(downtrends)
    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = _render_markdown(overall, by_tier, date_str, downtrends)
    (out_dir / f"ashare_downtrend_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {"date": date_str, "overall": overall, "by_tier": by_tier, "downtrends": downtrends}
    (out_dir / f"ashare_downtrend_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / f"ashare_downtrend_{date_str}.html").write_text(
        _histogram_html(overall, by_tier, date_str), encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_downtrend_{date_str}.md/json/html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
