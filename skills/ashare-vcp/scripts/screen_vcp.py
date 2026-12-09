"""A股 VCP 筛选 CLI：趋势模板 + 波动收缩 + 量能枯竭。

用法：
    # 在线：快照粗筛 → 日线缓存 → 趋势模板与 VCP 检测
    python3 skills/ashare-vcp/scripts/screen_vcp.py --output-dir reports/

    # 离线 fixture（bars 目录 + snapshot.csv + _benchmark.csv）
    python3 skills/ashare-vcp/scripts/screen_vcp.py --fixture-dir <dir> --output-dir <dir>

输出：reports/ashare_vcp_YYYYMMDD.{md,json}
退出码：0 成功；1 数据不可用；2 缺少依赖。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vcp_math as vm

_REPO_ROOT = Path(__file__).resolve().parents[3]
_REPO_SCRIPTS = _REPO_ROOT / "scripts"
_ASHARE = _REPO_SCRIPTS / "ashare"
for p in (str(_ASHARE), str(_REPO_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from signal_filters import adjust_pivot, extension_from_closes, reference_close

GATE_STATE_FILE = _REPO_ROOT / "data" / "ashare" / "market_gate.json"
BENCHMARK_SYMBOL = "sh000300"
MIN_PRICE, MAX_PRICE, MIN_FLOAT_MV_YI, MIN_TURNOVER = 3.0, 300.0, 20.0, 0.5
RS_LOOKBACK = 120


def load_gate(gate_file: Path | None) -> dict | None:
    if gate_file and gate_file.exists():
        return json.loads(gate_file.read_text(encoding="utf-8"))
    return None


def period_gain(closes: np.ndarray, lookback: int = RS_LOOKBACK) -> float | None:
    c = np.asarray(closes, float)
    c = c[~np.isnan(c)]
    if len(c) < 2:
        return None
    window = c[-(lookback + 1) :]
    if window[0] <= 0:
        return None
    return float(window[-1] / window[0] - 1)


def rs_percentiles(gains: dict[str, float], benchmark_gain: float) -> dict[str, float]:
    excess = {k: v - benchmark_gain for k, v in gains.items()}
    ordered = sorted(excess.values())
    n = len(ordered)
    out = {}
    for k, e in excess.items():
        below = sum(1 for x in ordered if x < e)
        out[k] = round(below / (n - 1) * 100, 1) if n > 1 else 50.0
    return out


def _num(v) -> float | None:
    try:
        return None if v is None or pd.isna(v) else float(v)
    except (TypeError, ValueError):
        return None


def prefilter_by_trend(price_data: dict, rs_pcts: dict) -> list[str]:
    """趋势模板前置：返回模板通过的代码列表（含 RS 分位判定）。

    根因修复（2026-12-09）：原流程先按成交额排序截断（head 300）再跑
    趋势模板，把"趋势合格但成交额排名靠后"的票（老百姓类）在截断处
    漏掉。趋势模板通过率仅 ~2.4%，应先作为第一过滤条件。
    """
    return [
        code
        for code, (_name, closes, _bars) in price_data.items()
        if vm.trend_template(closes, rs_pcts.get(code))["ok"]
    ]


def analyze_stock(
    code: str,
    name: str,
    closes: np.ndarray,
    bars: pd.DataFrame,
    rs_pct: float | None,
    prev_close: float | None = None,
    live_price: float | None = None,
) -> dict | None:
    trend = vm.trend_template(closes, rs_pct)
    if not trend["ok"]:
        return {
            "code": code,
            "name": name,
            "trend_ok": False,
            "fail_reasons": trend["fail_reasons"],
        }
    contractions = vm.recent_contractions(closes)
    shrinking = vm.is_shrinking(contractions)
    dryup = vm.volume_dryup(bars, contractions)
    pivot_raw = vm.pivot_price(contractions)
    close = float(closes[-1])
    base_close = reference_close(bars["date"].tolist(), closes.tolist())
    pivot, factor = adjust_pivot(pivot_raw, base_close, prev_close)
    price = float(live_price) if live_price else close
    distance = round((pivot - price) / pivot * 100, 2) if pivot else None
    final_depth = contractions[-1]["depth_pct"] if contractions else None
    ext = extension_from_closes(closes)
    scored = vm.score_vcp(trend["ok"], len(contractions), shrinking, dryup, final_depth, distance)
    return {
        "code": code,
        "name": name,
        "trend_ok": True,
        "rs_percentile": rs_pct,
        "close": close,
        "contraction_count": len(contractions),
        "contractions": contractions,
        "shrinking": shrinking,
        "volume_dryup": dryup,
        "pivot": pivot,
        "distance_to_pivot_pct": distance,
        "final_depth_pct": final_depth,
        "ret_20d_pct": ext["ret_20d_pct"],
        "dist_ma20_pct": ext["dist_ma20_pct"],
        "extended": ext["extended"],
        **({"ex_rights_factor": round(factor, 4)} if factor != 1.0 else {}),
        "scores": scored["scores"],
        "total": scored["total"],
        "grade": "EXT" if ext["extended"] else scored["grade"],
    }


def render_markdown(
    cands: list[dict],
    near_misses: list[dict],
    rejected: list[dict],
    gate: dict | None,
    date_str: str,
    scanned: int,
) -> str:
    lines = [f"# A股 VCP 筛选报告（{date_str}）", ""]
    if gate:
        lines.append(f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）")
        lines.append("")
    lines += [
        f"扫描 {scanned} 只；趋势模板通过且形成 VCP：{len(cands)} 只。",
        "",
        "> 趋势模板：价格>MA50>MA150>MA200、MA200 上行、距 52 周高≤25%、"
        "高于 52 周低≥30%、RS 分位≥70。VCP = 回撤逐次收窄 + 量能枯竭。",
        "",
        "| 代码 | 名称 | 等级 | 总分 | 收缩次数 | 末次深度% | 买点价 | 距买点% | 距MA20% | 20日涨幅% | RS |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in cands:
        lines.append(
            f"| {c['code']} | {c['name']} | {c['grade']} | {c['total']} "
            f"| {c['contraction_count']} | {c['final_depth_pct']} "
            f"| {c['pivot']} | {c['distance_to_pivot_pct']} "
            f"| {c.get('dist_ma20_pct', '-')} | {c.get('ret_20d_pct', '-')} | {c['rs_percentile']} |"
        )
    if near_misses:
        lines += [
            "",
            "## 趋势通过但收缩未成立的近失（前 20 条）",
            "",
            "| 代码 | 名称 | 收缩深度% | 末次深度% | 买点价 | 距买点% | 量能枯竭 |",
            "|---|---|---|---|---|---|---|",
        ]
        for c in near_misses[:20]:
            depths = " → ".join(str(x["depth_pct"]) for x in c["contractions"])
            lines.append(
                f"| {c['code']} | {c['name']} | {depths} | {c['final_depth_pct']} "
                f"| {c['pivot']} | {c['distance_to_pivot_pct']} | {c['volume_dryup']} |"
            )
    if rejected:
        lines += [
            "",
            "## 趋势模板未通过（前 20 条）",
            "",
            "| 代码 | 名称 | 原因 |",
            "|---|---|---|",
        ]
        for r in rejected[:20]:
            lines.append(f"| {r['code']} | {r['name']} | {'；'.join(r['fail_reasons'])} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股 VCP 筛选（趋势模板 + 波动收缩）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument(
        "--max-candidates",
        type=int,
        default=300,
        help="已弃用：趋势模板前置后不再按成交额截断（保留仅为 CLI 兼容）",
    )
    parser.add_argument("--min-total", type=int, default=0)
    parser.add_argument(
        "--include-uncached",
        action="store_true",
        help="补拉无日线缓存的票后再跑趋势模板（收盘链路建议开启，盘中跳过更快）",
    )
    parser.add_argument(
        "--gate-file", help="市场闸门 JSON；缺省自动找 data/ashare/market_gate.json"
    )
    parser.add_argument("--no-gate", action="store_true")
    parser.add_argument(
        "--bar-source",
        choices=["auto", "em", "tx"],
        default="auto",
        help="日线数据源：auto=东财失败自动切腾讯（默认），em=仅东财，tx=仅腾讯",
    )
    parser.add_argument("--fixture-dir", help="离线模式：bars 目录 + snapshot.csv + _benchmark.csv")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    price_data: dict[str, tuple[str, np.ndarray, pd.DataFrame]] = {}
    quotes: dict[str, tuple[float | None, float | None]] = {}
    benchmark_gain: float | None = None
    scanned = 0

    if args.fixture_dir:
        fix = Path(args.fixture_dir)
        snapshot = pd.read_csv(fix / "snapshot.csv", dtype={"code": str})
        names = dict(zip(snapshot["code"], snapshot["name"]))
        quotes = {
            str(r["code"]): (_num(r.get("prev_close")), _num(r.get("price")))
            for _, r in snapshot.iterrows()
        }
        for path in sorted((fix / "bars").glob("*.csv")):
            code = path.stem
            bars = pd.read_csv(path)
            if code == "_benchmark":
                benchmark_gain = period_gain(bars["close"].to_numpy(float))
                continue
            scanned += 1
            price_data[code] = (names.get(code, code), bars["close"].to_numpy(float), bars)
    else:
        try:
            import akshare as ak
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r skills/ashare-vcp/requirements.txt",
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
        df["code"] = df["code"].astype(str)
        # 不再按成交额截断（head 300）：趋势模板前置，流动性排序不再过滤候选
        # （2026-12-09 老百姓类"趋势合格但成交额靠后"漏票根因修复）
        quotes = {
            str(r["code"]): (_num(r.get("prev_close")), _num(r.get("price")))
            for _, r in df.iterrows()
        }
        names = dict(zip(df["code"], df["name"]))
        try:
            index_raw = ak.stock_zh_index_daily_tx(symbol=BENCHMARK_SYMBOL)
            benchmark_gain = period_gain(index_raw["close"].to_numpy(float))
        except Exception as exc:
            print(f"警告: 基准指数获取失败（{exc}），RS 按绝对涨幅分位", file=sys.stderr)
        if benchmark_gain is None:
            benchmark_gain = 0.0

        # 阶段 1：读全市场缓存日线（不联网），以全市场为基准计算 RS 分位
        for _, row in df.iterrows():
            bars = dl.load_cached_bars(str(row["code"]), days=300)
            if bars is None:
                continue
            price_data[str(row["code"])] = (
                row["name"],
                bars["close"].to_numpy(float),
                bars,
            )
        gains = {
            code: g
            for code, (_n, closes, _b) in price_data.items()
            if (g := period_gain(closes)) is not None
        }
        pcts = rs_percentiles(gains, benchmark_gain or 0.0)

        # 阶段 2：趋势模板前置（缓存数据粗筛）
        trend_passed = prefilter_by_trend(price_data, pcts)
        uncached = [c for c in df["code"] if c not in price_data]
        if args.include_uncached and uncached:
            res = dl.update_bars_cache(uncached, days=300, source=args.bar_source)
            still = set(res["failed"])
            for code in uncached:
                if code in still:
                    continue
                bars = dl.get_daily_bars(code)
                if bars.empty:
                    continue
                price_data[code] = (names.get(code, code), bars["close"].to_numpy(float), bars)
                g = period_gain(price_data[code][1])
                if g is not None:
                    gains[code] = g
            pcts = rs_percentiles(gains, benchmark_gain or 0.0)
            trend_passed += [c for c in prefilter_by_trend(
                {c: price_data[c] for c in uncached if c in price_data}, pcts
            ) if c not in trend_passed]
            uncached = [c for c in uncached if c not in price_data]
        print(
            f"全市场粗筛 {len(df)} 只 → 缓存覆盖 {len(price_data)} 只 → "
            f"趋势模板前置通过 {len(trend_passed)} 只"
            f"（未缓存 {len(uncached)} 只{'，已跳过' if not args.include_uncached else ''}）",
            flush=True,
        )

        # 阶段 3：刷新通过票日线（智能跳过已新鲜，仅过期票联网）
        res = dl.update_bars_cache(trend_passed, days=300, source=args.bar_source)
        failed = set(res["failed"])
        price_data = {}
        for code in trend_passed:
            if code in failed:
                continue
            bars = dl.get_daily_bars(code)
            if bars.empty:
                continue
            price_data[code] = (names.get(code, code), bars["close"].to_numpy(float), bars)
            scanned += 1
        if not price_data:
            print("错误: 日线数据全部缺失", file=sys.stderr)
            return 1
        # 阶段 4：全市场 gains 基准 + 通过票最新 closes 重算 RS 分位
        for code, (_n, closes, _b) in price_data.items():
            g = period_gain(closes)
            if g is not None:
                gains[code] = g
        pcts = rs_percentiles(gains, benchmark_gain or 0.0)

    if args.fixture_dir:
        # fixture 模式：对全部 fixture 数据计算 gains/RS 分位（在线模式
        # 已在上文按全市场基准算好）
        gains = {
            code: g
            for code, (_n, closes, _b) in price_data.items()
            if (g := period_gain(closes)) is not None
        }
        pcts = rs_percentiles(gains, benchmark_gain or 0.0)

    results: list[dict] = []
    for code, (name, closes, bars) in price_data.items():
        prev_close, live_price = quotes.get(code, (None, None))
        r = analyze_stock(
            code,
            name,
            closes,
            bars,
            pcts.get(code),
            prev_close=prev_close,
            live_price=live_price,
        )
        if r is not None:
            results.append(r)
    cands = [
        r
        for r in results
        if r["trend_ok"]
        and r["contraction_count"] >= 2
        and r["shrinking"]
        and r["total"] >= args.min_total
    ]
    cands.sort(key=lambda c: -c["total"])
    rejected = [r for r in results if not r["trend_ok"]]
    near_misses = [
        r for r in results if r["trend_ok"] and r["contraction_count"] >= 2 and not r["shrinking"]
    ]
    near_misses.sort(key=lambda c: -(c["final_depth_pct"] or 0))

    gate = None
    if not args.no_gate:
        gate_file = Path(args.gate_file) if args.gate_file else GATE_STATE_FILE
        gate = load_gate(gate_file)

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(cands, near_misses, rejected, gate, date_str, scanned)
    (out_dir / f"ashare_vcp_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {
        "date": date_str,
        "scanned": scanned,
        "gate": gate,
        "candidates": cands,
        "near_misses": [
            {
                "code": r["code"],
                "name": r["name"],
                "contraction_depths": [c["depth_pct"] for c in r["contractions"]],
                "final_depth_pct": r["final_depth_pct"],
                "pivot": r["pivot"],
                "distance_to_pivot_pct": r["distance_to_pivot_pct"],
                "total": r["total"],
                "grade": r["grade"],
                "volume_dryup": r["volume_dryup"],
            }
            for r in near_misses
        ],
        "rejected": [
            {"code": r["code"], "name": r["name"], "fail_reasons": r["fail_reasons"]}
            for r in rejected
        ],
    }
    (out_dir / f"ashare_vcp_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_vcp_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
