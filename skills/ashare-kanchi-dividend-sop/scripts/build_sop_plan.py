"""A股 Kanchi 红利 SOP：五步评分与买点计划。

用法：
    # 从分红筛选器输出取候选
    python3 skills/ashare-kanchi-dividend-sop/scripts/build_sop_plan.py \
        --input reports/ashare_dividend_20261202.json --output-dir reports/

    # 指定代码 / 离线 fixture
    python3 skills/ashare-kanchi-dividend-sop/scripts/build_sop_plan.py --codes 601398 600900
    python3 skills/ashare-kanchi-dividend-sop/scripts/build_sop_plan.py \
        --fixture-dir <dir> --output-dir <dir>

输出：reports/ashare_kanchi_sop_YYYYMMDD.{md,json}
退出码：0 成功；1 数据不可用；2 缺少依赖。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kanchi_math as km

_REPO_ROOT = Path(__file__).resolve().parents[3]
_REPO_SCRIPTS = _REPO_ROOT / "scripts"
_ASHARE = _REPO_SCRIPTS / "ashare"
for p in (str(_ASHARE), str(_REPO_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

DIV_CACHE_DIR = _REPO_ROOT / "data" / "ashare" / "dividends"
CACHE_TTL_DAYS = 7
_REPORT_PERIODS = ((12, 31, 120), (9, 30, 31), (6, 30, 62), (3, 31, 30))


def latest_report_date(today: str) -> str:
    d = pd.Timestamp(today)
    for month, day, lag in _REPORT_PERIODS:
        cand = pd.Timestamp(year=d.year, month=month, day=day)
        if cand + pd.Timedelta(days=lag) <= d:
            return cand.strftime("%Y%m%d")
    return pd.Timestamp(year=d.year - 1, month=9, day=30).strftime("%Y%m%d")


def parse_yearly(df: pd.DataFrame) -> dict[int, float]:
    if df is None or df.empty:
        return {}
    work = df[(df["进度"] == "实施") & (df["除权除息日"].notna())].copy()
    if work.empty:
        return {}
    work["_year"] = pd.to_datetime(work["除权除息日"]).dt.year
    work["_dps"] = pd.to_numeric(work["派息"], errors="coerce").fillna(0.0) / 10.0
    grouped = work.groupby("_year")["_dps"].sum().round(4)
    return {int(y): float(v) for y, v in grouped.items() if v > 0}


def compute_streak(yearly: dict[int, float], as_of_year: int) -> tuple[int, bool]:
    """连续分红年数与最近一年是否不砍息。"""
    if not yearly:
        return 0, False
    years = sorted(yearly)
    latest = as_of_year if as_of_year in yearly else as_of_year - 1
    if latest not in yearly:
        latest = years[-1]
    streak = 1
    y = latest - 1
    while y in yearly:
        streak += 1
        y -= 1
    no_cut = True
    if latest - 1 in yearly:
        no_cut = yearly[latest] >= yearly[latest - 1] * 0.9
    return streak, no_cut


def evaluate(
    code: str,
    name: str,
    price: float,
    pe: float | None,
    pb: float | None,
    roe: float | None,
    eps: float | None,
    ocfps: float | None,
    yearly: dict[int, float],
    bars: pd.DataFrame,
    as_of_year: int,
    yield_floor: float,
    alpha_pp: float,
) -> dict:
    streak, no_cut = compute_streak(yearly, as_of_year)
    latest_dps = yearly[max(yearly)] if yearly else None
    yield_pct = round(latest_dps / price * 100, 2) if latest_dps and price > 0 else None
    payout = km.payout_ratio(latest_dps, eps)
    avg_yield = km.avg_historical_yield(bars, yearly)
    bp = km.buy_price(latest_dps, avg_yield, alpha_pp) if latest_dps and avg_yield else None
    steps = {
        "s1": km.step_yield(yield_pct, yield_floor),
        "s2": km.step_sustainability(streak, no_cut),
        "s3": km.step_quality(roe, eps, ocfps),
        "s4": km.step_valuation(pe, pb, payout),
        "s5": km.step_entry(price, bp),
    }
    return {
        "code": code,
        "name": name,
        "price": price,
        "dps_latest": latest_dps,
        "yield_pct": yield_pct,
        "streak": streak,
        "no_cut": no_cut,
        "pe": pe,
        "pb": pb,
        "payout": payout,
        "roe": roe,
        "eps": eps,
        "ocfps": ocfps,
        "avg_hist_yield_pct": avg_yield,
        "buy_price": bp,
        "steps": steps,
        "tier": km.tier(steps),
    }


def render_markdown(
    cands: list[dict], date_str: str, yield_floor: float, alpha_pp: float, gate: dict | None = None
) -> str:
    lines = [f"# A股 Kanchi 红利 SOP（{date_str}）", ""]
    if gate:
        lines += [f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）", ""]
    lines += [
        f"> 门槛：股息率 ≥{yield_floor}%；买点 = 最新DPS / (历史平均股息率 + {alpha_pp}pp)。"
        "档位：PASS / WAIT_ENTRY / REVIEW / REJECT。",
        "",
        "| 代码 | 名称 | 现价 | 股息率% | 连续年 | PER×PBR | 派息率 | 买点 | 档位 | S1 | S2 | S3 | S4 | S5 |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in sorted(cands, key=lambda x: x["tier"]):
        st = c["steps"]
        per_x_pbr = st["s4"]["value"]["per_x_pbr"]
        marks = ["✅" if st[k]["pass"] else "❌" for k in ("s1", "s2", "s3", "s4", "s5")]
        lines.append(
            f"| {c['code']} | {c['name']} | {c['price']} | {c['yield_pct']} "
            f"| {c['streak']} | {per_x_pbr} | {c['payout']} | {c['buy_price']} "
            f"| {c['tier']} | " + " | ".join(marks) + " |"
        )
    return "\n".join(lines) + "\n"


def _fetch_dividends(code: str, cache_dir: Path, refresh: bool = False) -> pd.DataFrame | None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{code}.csv"
    if path.exists() and not refresh:
        if (time.time() - path.stat().st_mtime) / 86400 < CACHE_TTL_DAYS:
            try:
                return pd.read_csv(path)
            except Exception:
                pass
    try:
        import akshare as ak

        df = ak.stock_history_dividend_detail(symbol=code, indicator="分红")
        if df is not None and not df.empty:
            df.to_csv(path, index=False)
        return df
    except Exception as e:
        print(f"警告: {code} 分红明细拉取失败: {e}", file=sys.stderr)
        return None


def eval_from_local(
    code: str,
    name: str,
    price: float,
    pe: float | None,
    pb: float | None,
    fund: dict,
    div_df: pd.DataFrame,
    bars: pd.DataFrame,
    as_of_year: int,
    yield_floor: float,
    alpha_pp: float,
) -> dict:
    return evaluate(
        code,
        name,
        price,
        pe,
        pb,
        fund.get("roe"),
        fund.get("eps"),
        fund.get("ocfps"),
        parse_yearly(div_df),
        bars,
        as_of_year,
        yield_floor,
        alpha_pp,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股 Kanchi 红利 SOP（五步评分 + 买点）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--input", help="分红筛选器输出的 JSON（candidates[]）")
    parser.add_argument("--codes", nargs="*", help="直接指定代码")
    parser.add_argument("--yield-floor", type=float, default=3.0)
    parser.add_argument("--alpha-pp", type=float, default=0.5)
    parser.add_argument("--max-candidates", type=int, default=60)
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--cache-dir", default=str(DIV_CACHE_DIR))
    parser.add_argument(
        "--gate-file", help="市场闸门 JSON；缺省自动找 data/ashare/market_gate.json"
    )
    parser.add_argument("--no-gate", action="store_true")
    parser.add_argument("--fixture-dir", help="离线模式：snapshot/fundamentals/divs/bars")
    parser.add_argument("--fixture-fundamentals", default="fundamentals.csv")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    as_of_year = datetime.now().year
    cands: list[dict] = []

    if args.fixture_dir:
        fix = Path(args.fixture_dir)
        snapshot = pd.read_csv(fix / "snapshot.csv", dtype={"code": str})
        fund_df = pd.read_csv(fix / args.fixture_fundamentals, dtype={"股票代码": str})
        funds = {
            str(r["股票代码"]): {
                "roe": float(r["净资产收益率"]) if pd.notna(r["净资产收益率"]) else None,
                "eps": float(r["每股收益"]) if pd.notna(r["每股收益"]) else None,
                "ocfps": float(r["每股经营现金流量"]) if pd.notna(r["每股经营现金流量"]) else None,
            }
            for _, r in fund_df.iterrows()
        }
        selected = None
        if args.input:
            payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
            selected = {str(c["code"]) for c in payload.get("candidates", [])}
        elif args.codes:
            selected = set(args.codes)
        for _, row in snapshot.iterrows():
            code = row["code"]
            if selected is not None and code not in selected:
                continue
            div_path = fix / "divs" / f"{code}.csv"
            bars_path = fix / "bars" / f"{code}.csv"
            if not div_path.exists():
                continue
            bars = pd.read_csv(bars_path) if bars_path.exists() else pd.DataFrame()
            cands.append(
                eval_from_local(
                    code,
                    row["name"],
                    float(row["price"]),
                    float(row["pe_ttm"]) if pd.notna(row.get("pe_ttm")) else None,
                    float(row["pb"]) if pd.notna(row.get("pb")) else None,
                    funds.get(code, {}),
                    pd.read_csv(div_path),
                    bars,
                    as_of_year,
                    args.yield_floor,
                    args.alpha_pp,
                )
            )
    else:
        try:
            import akshare as ak
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-kanchi-dividend-sop/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        import data_layer as dl

        today = datetime.now().strftime("%Y-%m-%d")
        raw = ak.stock_yjbb_em(date=latest_report_date(today))
        funds = {}
        for _, r in raw.iterrows():
            code = str(r.get("股票代码", "")).strip()
            if not code:
                continue
            funds[code] = {
                "roe": pd.to_numeric(r.get("净资产收益率"), errors="coerce"),
                "eps": pd.to_numeric(r.get("每股收益"), errors="coerce"),
                "ocfps": pd.to_numeric(r.get("每股经营现金流量"), errors="coerce"),
            }
        snapshot = dl.get_snapshot().set_index("code")
        if args.input:
            payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
            codes = [str(c["code"]) for c in payload.get("candidates", [])]
        elif args.codes:
            codes = args.codes
        else:
            print("错误: 需要 --input 或 --codes", file=sys.stderr)
            return 1
        codes = [c for c in codes if c in snapshot.index][: args.max_candidates]
        print(f"评估 {len(codes)} 只，补日线与分红明细...", flush=True)
        res = dl.update_bars_cache(codes, days=400)
        failed = set(res["failed"])
        for code in codes:
            if code in failed:
                continue
            row = snapshot.loc[code]
            div = _fetch_dividends(code, Path(args.cache_dir), args.refresh)
            if div is None:
                continue
            f = funds.get(code, {})
            cands.append(
                evaluate(
                    code,
                    row["name"],
                    float(row["price"]),
                    float(row["pe_ttm"]) if pd.notna(row["pe_ttm"]) else None,
                    float(row["pb"]) if pd.notna(row["pb"]) else None,
                    None if pd.isna(f.get("roe")) else float(f["roe"]),
                    None if pd.isna(f.get("eps")) else float(f["eps"]),
                    None if pd.isna(f.get("ocfps")) else float(f["ocfps"]),
                    parse_yearly(div),
                    dl.get_daily_bars(code),
                    as_of_year,
                    args.yield_floor,
                    args.alpha_pp,
                )
            )

    gate = None
    if not args.no_gate:
        gate_file = Path(args.gate_file) if args.gate_file else Path("data/ashare/market_gate.json")
        if gate_file.exists():
            gate = json.loads(gate_file.read_text(encoding="utf-8"))
    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(cands, date_str, args.yield_floor, args.alpha_pp, gate)
    (out_dir / f"ashare_kanchi_sop_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {
        "date": date_str,
        "yield_floor": args.yield_floor,
        "alpha_pp": args.alpha_pp,
        "gate": gate,
        "candidates": cands,
    }
    (out_dir / f"ashare_kanchi_sop_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_kanchi_sop_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
