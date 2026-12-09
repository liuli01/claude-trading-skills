"""A股动量突破筛选器：两阶段（快照粗筛 → 日线精筛）。"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import data_layer as dl
import pandas as pd
from signal_filters import adjust_pivot, extension_from_closes, reference_close


def coarse_filter(
    snapshot: pd.DataFrame,
    min_price: float = 3.0,
    max_price: float = 300.0,
    min_float_mv_yi: float = 20.0,
    min_turnover_rate: float = 0.5,
) -> pd.DataFrame:
    """Stage 1 粗筛：排除 ST/停牌，保留价格/流通市值/换手率达标者。"""
    mask = (
        ~snapshot["name"].astype(str).str.contains("ST", na=False)
        & snapshot["price"].between(min_price, max_price)
        & (snapshot["float_mv_yi"] >= min_float_mv_yi)
        & (snapshot["turnover_rate"] >= min_turnover_rate)
        & (snapshot["volume_lots"].fillna(0) > 0)
    )
    return snapshot[mask].reset_index(drop=True)


def prefilter_by_trend(codes: list[str], bars_loader=None) -> tuple[list[str], list[str]]:
    """趋势模板前置：用缓存日线先淘汰 97%+ 的票，返回（通过列表, 无缓存列表）。

    根因修复（2026-12-09）：原流程"先按换手率截断再跑趋势模板"，会把
    "趋势合格但换手率低"的票（老百姓类）在截断处漏掉。趋势模板通过率
    仅 ~2.4%，应先作为第一过滤条件。此处只做粗筛，趋势判定在 Stage 2
    用刷新后的日线重跑。
    """
    if bars_loader is None:
        bars_loader = dl.load_cached_bars
    passed, uncached = [], []
    for code in codes:
        bars = bars_loader(code)
        if bars is None or bars.empty:
            uncached.append(code)
            continue
        if trend_template(bars)["pass"]:
            passed.append(code)
    return passed, uncached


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
    fail = {
        "pass": False,
        "above_ma50_ma150": False,
        "ma200_rising": False,
        "near_52w_high": False,
        "above_52w_low_30": False,
    }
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
    return {
        "range_5d": r5,
        "range_10d": r10,
        "range_20d": r20,
        "contracting": bool(r5 < r10 < r20),
        "volume_drying": bool(v5 < v20),
    }


def pivot_info(bars: pd.DataFrame) -> dict:
    pivot = float(bars["high"].tail(20).max())
    c = float(bars["close"].iloc[-1])
    dist = (pivot - c) / pivot * 100
    return {"pivot": pivot, "distance_to_pivot_pct": float(dist), "near_pivot": bool(dist <= 5.0)}


# 延伸度阈值见 signal_filters：20 日涨幅 >50% 或距 MA20 >25% → EXTENDED，不设买点
def extension_info(bars: pd.DataFrame) -> dict:
    """延伸度：20 日涨幅与距 MA20 乖离，任一超限即视为 EXTENDED。"""
    return extension_from_closes(bars["close"])


def grade(trend: dict, contraction: dict, pivot: dict, extended: bool = False) -> str | None:
    if not trend.get("pass"):
        return None
    if extended:
        return "EXT"
    misses = [
        not contraction.get("contracting"),
        not contraction.get("volume_drying"),
        not pivot.get("near_pivot"),
    ].count(True)
    return {0: "A", 1: "B", 2: "C"}.get(misses)


def _fmt(v, spec: str = ".2f") -> str:
    return format(v, spec) if v is not None else "-"


GATE_STATE_FILE = Path(__file__).resolve().parents[2] / "data" / "ashare" / "market_gate.json"


def load_gate(state_file: Path | None = None) -> dict | None:
    """读取市场闸门状态（market_gate.json）；缺失或损坏返回 None。"""
    path = state_file or GATE_STATE_FILE
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def gate_header(gate: dict | None, today_str: str) -> list[str]:
    """报告头部闸门行。today_str 格式 YYYY-MM-DD 或 YYYYMMDD。"""
    if gate is None:
        return ["> 市场闸门: 未运行（python3 skills/ashare-market-gate/scripts/market_gate.py）"]
    day = today_str.replace("-", "")
    gate_day = str(gate.get("date", "")).replace("-", "")
    if gate_day != day:
        return [f"> 市场闸门: ⚠️ 状态过期（数据日期 {gate.get('date')}），请先运行 market_gate.py"]
    level = gate["level"]
    line = f"> 市场闸门: {level}（新仓上限 {gate['position_cap_pct']}%）"
    lines = [line]
    if level in ("HIGH", "SEVERE"):
        lines.append("> ⚠️ 闸门高位风险：本报告新买点全部降级处理，SEVERE 时禁止开新仓")
    return lines


def write_report(candidates: list[dict], output_dir: Path, date_str: str, gate: dict | None = None):
    md_path = output_dir / f"ashare_momentum_{date_str}.md"
    json_path = output_dir / f"ashare_momentum_{date_str}.json"
    output_dir.mkdir(parents=True, exist_ok=True)
    ext_count = sum(1 for c in candidates if c.get("extended"))
    ext_note = f"，其中延伸过度 {ext_count} 只（不设买点，等重新筑底）" if ext_count else ""
    lines = [
        f"# A 股动量突破筛选报告（{date_str}）",
        "",
        *gate_header(gate, date_str),
        "",
        f"入选 {len(candidates)} 只（趋势模板通过，按评级与距 pivot 幅度排序{ext_note}）",
        "",
        "| 代码 | 名称 | 现价 | 涨跌幅% | 收缩比(5/20日) | pivot | 距pivot% | 距MA20% | 20日涨幅% | 评级 | 备注 |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in candidates:
        ratio = f"{c['range_5d']:.1f}/{c['range_20d']:.1f}"
        note = "延伸过度" if c.get("extended") else ""
        if c.get("ex_rights_factor"):
            note = f"{note} 除权调整×{c['ex_rights_factor']:.3f}".strip()
        lines.append(
            f"| {c['code']} | {c['name']} | {_fmt(c.get('price'))} "
            f"| {_fmt(c.get('change_pct'), '+.2f')} "
            f"| {ratio} | {c['pivot']:.2f} | {c['distance_to_pivot_pct']:.1f} "
            f"| {_fmt(c.get('dist_ma20_pct'), '.1f')} | {_fmt(c.get('ret_20d_pct'), '.1f')} "
            f"| {c['grade']} | {note} |"
        )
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
    parser.add_argument(
        "--include-uncached",
        action="store_true",
        help="补拉无日线缓存的票后再跑趋势模板（收盘链路建议开启，盘中跳过更快）",
    )
    parser.add_argument("--codes", nargs="*", help="调试用：只跑指定代码（如 600519 002194）")
    parser.add_argument(
        "--bar-source",
        choices=["auto", "em", "tx"],
        default="auto",
        help="日线数据源：auto=东财失败自动切腾讯（默认），em=仅东财，tx=仅腾讯",
    )
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument(
        "--gate-file",
        default=str(GATE_STATE_FILE),
        help="市场闸门状态 JSON（默认 data/ashare/market_gate.json）",
    )
    parser.add_argument("--no-gate", action="store_true", help="不读取市场闸门状态")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    if args.codes:
        candidates = pd.DataFrame(
            {
                "code": args.codes,
                "name": args.codes,
                "price": [None] * len(args.codes),
                "change_pct": [None] * len(args.codes),
            }
        )
    else:
        snapshot = dl.get_snapshot(refresh=args.refresh_snapshot)
        if snapshot.empty:
            print("错误: 快照为空，无法粗筛", file=sys.stderr)
            return 1
        base = coarse_filter(
            snapshot, min_turnover_rate=args.min_turnover_rate, min_float_mv_yi=args.min_float_mv_yi
        )
        total = len(base)
        # 趋势模板前置：先用缓存日线淘汰 97%+ 的票（2026-12-09 老百姓类漏票根因修复）
        passed, uncached = prefilter_by_trend(list(base["code"]))
        if args.include_uncached and uncached:
            dl.update_bars_cache(uncached, source=args.bar_source)
            extra, uncached = prefilter_by_trend(uncached)
            passed += extra
        candidates = base[base["code"].isin(passed)].reset_index(drop=True)
        # 趋势通过超过上限时才按换手率截断（通过率 ~2.4%，正常不触发）
        candidates, _ = select_stage2(candidates, args.max_candidates)
        print(
            f"Stage 1 完成: 粗筛 {total} 只 → 趋势模板前置通过 {len(passed)} 只"
            f"（未缓存 {len(uncached)} 只跳过），进入 Stage 2 刷新日线..."
        )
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
        ext = extension_info(bars)
        last_close = float(bars["close"].iloc[-1])
        base_close = reference_close(bars["date"].tolist(), bars["close"].tolist())
        adj_pivot, factor = adjust_pivot(pivot["pivot"], base_close, row.get("prev_close"))
        live_price = row.get("price")
        if live_price is None or pd.isna(live_price):
            live_price = last_close
        dist = (adj_pivot - float(live_price)) / adj_pivot * 100
        pivot = {
            "pivot": adj_pivot,
            "distance_to_pivot_pct": float(dist),
            "near_pivot": bool(dist <= 5.0),
        }
        if factor != 1.0:
            pivot["ex_rights_factor"] = round(factor, 4)
        g = grade(trend, contraction, pivot, extended=ext["extended"])
        if g is None:
            continue
        picks.append(
            {
                "code": row["code"],
                "name": row["name"],
                "price": row.get("price"),
                "change_pct": row.get("change_pct"),
                "grade": g,
                "trend": trend,
                **contraction,
                **ext,
                **pivot,
            }
        )
    picks.sort(key=lambda c: (c["grade"], c["distance_to_pivot_pct"]))
    date_str = datetime.now().strftime("%Y%m%d")
    gate = None if args.no_gate else load_gate(Path(args.gate_file))
    md_path, json_path = write_report(picks, Path(args.output_dir), date_str, gate=gate)
    print(f"\n入选 {len(picks)} 只 | 报告: {md_path} / {json_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
