"""A股 CANSLIM-lite 筛选器 CLI：C/A/N/S/L 五维财务技术评分 + M 闸门对接。

用法：
    # 在线模式
    python3 skills/ashare-canslim-lite/scripts/screen_canslim.py --output-dir reports/

    # 离线 fixture
    python3 skills/ashare-canslim-lite/scripts/screen_canslim.py \
        --fixture-dir <dir> --output-dir <dir>

输出：reports/ashare_canslim_YYYYMMDD.{md,json}
退出码：0 成功；1 数据不可用；2 缺少依赖。
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import canslim_score as cs

_REPO_ROOT = Path(__file__).resolve().parents[3]
_REPO_SCRIPTS = _REPO_ROOT / "scripts"
_ASHARE = _REPO_SCRIPTS / "ashare"
for p in (str(_ASHARE), str(_REPO_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

GATE_STATE_FILE = _REPO_ROOT / "data" / "ashare" / "market_gate.json"
BENCHMARK_SYMBOL = "sh000300"
MIN_PRICE, MAX_PRICE, MIN_FLOAT_MV_YI, MIN_TURNOVER = 3.0, 300.0, 30.0, 0.5


def _num(v) -> float | None:
    """NaN/None → None。"""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def pe_from_annual(fund: dict, annual: dict, price) -> float | None:
    """用年报 EPS 估算 PE（负值即亏损）；年报缺失或为 0 时退回当期 EPS。

    优先年报是因为当季 EPS 为正不代表滚动盈利为正——低基数或 Q4 大额亏损
    都会让"净利润同比 +30%"的股票实际处于亏损（PE_TTM < 0）。
    """
    p = _num(price)
    if not p or p <= 0:
        return None
    for source in (annual or {}, fund or {}):
        eps = _num(source.get("eps"))
        if eps:
            return round(p / eps, 2)
    return None


def pe_value(fund: dict, annual: dict, snap: dict) -> float | None:
    """市盈率：优先快照 PE_TTM（真实滚动盈利），缺失时用年报/当期 EPS 估算。"""
    pe = _num(snap.get("pe_ttm"))
    if pe is not None:
        return round(pe, 2)
    return pe_from_annual(fund, annual, snap.get("price"))


def load_gate(gate_file: Path | None) -> dict | None:
    if gate_file and gate_file.exists():
        return json.loads(gate_file.read_text(encoding="utf-8"))
    return None


def coarse_filter(snapshot: pd.DataFrame, fundamentals: dict[str, dict]) -> pd.DataFrame:
    """CANSLIM 粗筛：非 ST、价 3-300、流通市值≥30亿、换手≥0.5%、有当季盈利数据。"""
    df = snapshot[~snapshot["is_index"]].copy()
    df = df[~df["name"].str.contains("ST|退", na=False)]
    df = df[df["price"].between(MIN_PRICE, MAX_PRICE)]
    df = df[df["float_mv_yi"] >= MIN_FLOAT_MV_YI]
    df = df[df["turnover_rate"] >= MIN_TURNOVER]
    df = df[df["code"].isin(fundamentals)]
    df["_profit_yoy"] = df["code"].map(lambda c: fundamentals[c]["profit_yoy"] or -999.0)
    return df.sort_values("_profit_yoy", ascending=False)


def benchmark_bars(ak, days: int = 200) -> pd.DataFrame:
    """沪深300 日线（腾讯源），失败返回空表。"""
    try:
        raw = ak.stock_zh_index_daily_tx(symbol=BENCHMARK_SYMBOL)
    except Exception as exc:
        print(f"警告: 基准指数日线获取失败（{exc}）", file=sys.stderr)
        return pd.DataFrame(columns=["date", "close"])
    raw = raw.rename(columns={"date": "date"})
    raw["date"] = pd.to_datetime(raw["date"])
    return raw[["date", "close"]].tail(days).reset_index(drop=True)


def _gain_from_bars_dir(bars_dir: Path, code: str) -> float | None:
    path = bars_dir / f"{code}.csv"
    if not path.exists():
        return None
    return cs.period_gain(pd.read_csv(path))


def _collect_gains_fixture(bars_dir: Path, codes: list[str]) -> tuple[dict, float | None]:
    gains = {}
    for code in codes:
        g = _gain_from_bars_dir(bars_dir, code)
        if g is not None:
            gains[code] = g
    bench = _gain_from_bars_dir(bars_dir, "_benchmark")
    return gains, bench


def render_markdown(
    cands: list[dict],
    gate: dict | None,
    date_str: str,
    report_date: str,
    scanned: int,
    excluded_loss: int = 0,
    excluded_high_pe: int = 0,
    max_pe: float = 0.0,
) -> str:
    lines = [f"# A股 CANSLIM-lite 筛选报告（{date_str}）", ""]
    if gate:
        lines.append(f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）")
        lines.append("")
    lines += [
        f"财报期: {report_date}；扫描 {scanned} 只，评分 {len(cands)} 只。",
    ]
    if excluded_loss:
        lines.append(f"> 已剔除亏损股 {excluded_loss} 只（PE≤0 或无法计算盈利数据）。")
    if excluded_high_pe:
        lines.append(f"> 已剔除高估值 {excluded_high_pe} 只（PE > {max_pe:g}）。")
    lines += [
        "",
        "> I（机构）维度在 A 股无稳定免费数据，未计分；满分 100（C20 A20 N15 S15 L15 M15）。",
        "",
        "| 代码 | 名称 | 行业 | 总分 | 等级 | C | A | N | S | L | M | 距52周高% | PE | 净利同比% |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in cands:
        s = c["scores"]
        dist = f"{c['distance_from_high_pct']}" if c["distance_from_high_pct"] is not None else "-"
        yoy = f"{c['profit_yoy']}" if c["profit_yoy"] is not None else "-"
        pe = f"{c['pe']:.1f}" if c.get("pe") is not None else "-"
        lines.append(
            f"| {c['code']} | {c['name']} | {c['industry']} | {c['total']} | {c['grade']} "
            f"| {s['C']} | {s['A']} | {s['N']} | {s['S']} | {s['L']} | {s['M']} "
            f"| {dist} | {pe} | {yoy} |"
        )
    return "\n".join(lines) + "\n"


def _build_candidate(
    code: str,
    name: str,
    fund: dict,
    annual: dict,
    snap: dict,
    rs_pct: float | None,
    gate_level: str | None,
) -> dict:
    scored = cs.score_stock(fund, annual, snap, rs_pct, gate_level)
    return {
        "code": code,
        "name": name,
        "industry": fund.get("industry", ""),
        "profit_yoy": fund.get("profit_yoy"),
        "revenue_yoy": fund.get("revenue_yoy"),
        "roe": fund.get("roe"),
        "eps": fund.get("eps"),
        "pe": pe_value(fund, annual, snap),
        "price": snap.get("price"),
        "turnover_rate": snap.get("turnover_rate"),
        **scored,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股 CANSLIM-lite 筛选（C/A/N/S/L + 闸门 M）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--max-candidates", type=int, default=300)
    parser.add_argument("--min-total", type=int, default=0, help="报告最低总分过滤")
    parser.add_argument(
        "--gate-file", help="市场闸门 JSON；缺省自动找 data/ashare/market_gate.json"
    )
    parser.add_argument("--no-gate", action="store_true")
    parser.add_argument("--codes", nargs="*", help="只评分指定代码（跳过粗筛取样）")
    parser.add_argument(
        "--include-loss-makers",
        action="store_true",
        help="保留亏损股（默认剔除 PE≤0 或无盈利数据的标的）",
    )
    parser.add_argument(
        "--max-pe",
        type=float,
        default=300.0,
        help="PE 上限，超过则剔除；0 表示不设上限（默认 300）",
    )
    parser.add_argument("--fixture-dir", help="离线模式目录（fundamentals/annual/snapshot/bars）")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    gate = None
    if not args.no_gate:
        gate_file = Path(args.gate_file) if args.gate_file else GATE_STATE_FILE
        gate = load_gate(gate_file)
    gate_level = gate["level"] if gate else None

    rows: list[dict] = []
    report_date = ""
    if args.fixture_dir:
        fix = Path(args.fixture_dir)
        fundamentals = cs.parse_fundamentals(
            pd.read_csv(fix / "fundamentals.csv", dtype={"股票代码": str})
        )
        annual = cs.parse_fundamentals(pd.read_csv(fix / "annual.csv", dtype={"股票代码": str}))
        snapshot = pd.read_csv(fix / "snapshot.csv", dtype={"code": str})
        report_date = "fixture"
        if args.codes:
            snapshot = snapshot[snapshot["code"].isin(set(args.codes))]
        codes = list(snapshot["code"])
        gains, bench = _collect_gains_fixture(fix / "bars", codes)
        pcts = cs.rs_percentiles(gains, bench or 0.0) if gains else {}
        for _, row in snapshot.iterrows():
            code = row["code"]
            rows.append(
                _build_candidate(
                    code,
                    row["name"],
                    fundamentals.get(code, {}),
                    annual.get(code, {}),
                    row.to_dict(),
                    pcts.get(code),
                    gate_level,
                )
            )
    else:
        try:
            import akshare as ak  # noqa: F401
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-canslim-lite/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        import data_layer as dl

        today = datetime.now().strftime("%Y-%m-%d")
        report_date = cs.latest_report_date(today)
        annual_date = cs.prior_annual_date(report_date)
        print(f"拉取财报：当期 {report_date} / 年报 {annual_date} ...", flush=True)
        try:
            fundamentals = cs.parse_fundamentals(ak.stock_yjbb_em(date=report_date))
        except Exception as exc:
            print(f"错误: 当期财报拉取失败（{exc}）", file=sys.stderr)
            return 1
        try:
            annual = cs.parse_fundamentals(ak.stock_yjbb_em(date=annual_date))
        except Exception as exc:
            print(f"警告: 年报拉取失败（{exc}），A 维度按 0 分处理", file=sys.stderr)
            annual = {}
        snapshot = dl.get_snapshot()
        if snapshot.empty:
            print("错误: 快照为空", file=sys.stderr)
            return 1
        if args.codes:
            universe = snapshot[snapshot["code"].isin(set(args.codes))]
        else:
            universe = coarse_filter(snapshot, fundamentals).head(args.max_candidates)
        print(f"粗筛 {len(universe)} 只，补日线缓存（RS 120 日）...", flush=True)
        code_list = list(universe["code"])
        bar_res = dl.update_bars_cache(code_list)
        bench = cs.period_gain(benchmark_bars(ak))
        if bench is None:
            print("警告: 基准涨幅不可用，RS 按绝对涨幅分位", file=sys.stderr)
            bench = 0.0
        gains = {}
        for code in code_list:
            if code in set(bar_res["failed"]):
                continue
            g = cs.period_gain(dl.get_daily_bars(code))
            if g is not None:
                gains[code] = g
        pcts = cs.rs_percentiles(gains, bench) if gains else {}
        for _, row in universe.iterrows():
            code = row["code"]
            rows.append(
                _build_candidate(
                    code,
                    row["name"],
                    fundamentals.get(code, {}),
                    annual.get(code, {}),
                    row.to_dict(),
                    pcts.get(code),
                    gate_level,
                )
            )

    excluded_loss = 0
    excluded_high_pe = 0
    kept = []
    for r in rows:
        pe = r["pe"]
        if pe is None or pe <= 0:
            if args.include_loss_makers:
                kept.append(r)
            else:
                excluded_loss += 1
            continue
        if args.max_pe > 0 and pe > args.max_pe:
            excluded_high_pe += 1
            continue
        kept.append(r)
    rows = kept
    rows = [r for r in rows if r["total"] >= args.min_total]
    rows.sort(key=lambda r: -r["total"])

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(
        rows,
        gate,
        date_str,
        report_date,
        len(rows),
        excluded_loss,
        excluded_high_pe,
        args.max_pe,
    )
    (out_dir / f"ashare_canslim_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {
        "date": date_str,
        "report_date": report_date,
        "gate": gate,
        "count": len(rows),
        "excluded_loss_makers": excluded_loss,
        "excluded_high_pe": excluded_high_pe,
        "max_pe": args.max_pe,
        "note": "I dimension (institutional) not scored: no stable free A-share equivalent",
        "candidates": rows,
    }
    (out_dir / f"ashare_canslim_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_canslim_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
