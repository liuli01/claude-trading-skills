"""A股 Kanchi 红利复盘监控：对持仓/候选执行 T1–T5 触发检查。

用法：
    # 监控持仓 CSV（code,name,cost,buy_price[,shares]）
    python3 skills/ashare-kanchi-dividend-review-monitor/scripts/review_holdings.py \
        --holdings holdings.csv --yield-floor 3.0 --output-dir reports/

    # 监控 Kanchi SOP 输出中的候选
    python3 skills/ashare-kanchi-dividend-review-monitor/scripts/review_holdings.py \
        --input reports/ashare_kanchi_sop_20261202.json --yield-floor 3.0

    # 离线 fixture（snapshot/fundamentals/divs/holdings.csv）
    python3 skills/ashare-kanchi-dividend-review-monitor/scripts/review_holdings.py \
        --fixture-dir <dir> --holdings <csv>

输出：reports/ashare_kanchi_review_YYYYMMDD.{md,json}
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
import review_math as rm

_REPO_ROOT = Path(__file__).resolve().parents[3]
_REPO_SCRIPTS = _REPO_ROOT / "scripts"
_ASHARE = _REPO_SCRIPTS / "ashare"
for p in (str(_ASHARE), str(_REPO_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

DIV_CACHE_DIR = _REPO_ROOT / "data" / "ashare" / "dividends"
CACHE_TTL_DAYS = 7
GATE_STATE_FILE = _REPO_ROOT / "data" / "ashare" / "market_gate.json"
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


def load_holdings(path: Path | None, sop_input: Path | None) -> list[dict]:
    if path:
        df = pd.read_csv(path, dtype={"code": str})
        return df.to_dict("records")
    if sop_input:
        payload = json.loads(sop_input.read_text(encoding="utf-8"))
        rows = []
        for c in payload.get("candidates", []):
            rows.append(
                {
                    "code": str(c["code"]),
                    "name": c.get("name", ""),
                    "cost": c.get("price"),
                    "buy_price": c.get("buy_price"),
                }
            )
        return rows
    return []


def evaluate_holding(
    h: dict,
    price: float,
    roe: float | None,
    eps: float | None,
    yearly: dict[int, float],
    has_report: bool,
    yield_floor: float,
) -> dict:
    dps = yearly[max(yearly)] if yearly else None
    yield_pct = round(dps / price * 100, 2) if dps and price > 0 else None
    buy_price = h.get("buy_price")
    if buy_price is not None and pd.isna(buy_price):
        buy_price = None
    triggers = {
        "t1": rm.t1_dividend_cut(yearly),
        "t2": rm.t2_yield_low(yield_pct, yield_floor),
        "t3": rm.t3_quality(roe, eps),
        "t4": rm.t4_price_breakdown(price, buy_price),
        "t5": rm.t5_report_missing(has_report),
    }
    return {
        "code": h["code"],
        "name": h.get("name", h["code"]),
        "price": price,
        "cost": h.get("cost"),
        "buy_price": buy_price,
        "dps_latest": dps,
        "yield_pct": yield_pct,
        "roe": roe,
        "eps": eps,
        "triggers": triggers,
        "severity": rm.severity(triggers),
    }


def render_markdown(queue: list[dict], date_str: str, yield_floor: float, gate: dict | None) -> str:
    order = {"REVIEW": 0, "WARN": 1, "OK": 2}
    rows = sorted(queue, key=lambda x: (order[x["severity"]], x["code"]))
    lines = [f"# A股 Kanchi 红利复盘（{date_str}）", ""]
    if gate:
        lines += [f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）", ""]
    lines += [
        f"> 股息率门槛 {yield_floor}%；T1 砍息 / T2 收益率过低 / T3 质量恶化 / "
        "T4 破位 / T5 披露缺失。",
        "",
        "| 代码 | 名称 | 严重度 | 现价 | 买点 | 股息率% | ROE | T1 | T2 | T3 | T4 | T5 |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in rows:
        t = c["triggers"]
        marks = ["⚠" if t[k] else "·" for k in ("t1", "t2", "t3", "t4", "t5")]
        lines.append(
            f"| {c['code']} | {c['name']} | {c['severity']} | {c['price']} "
            f"| {c['buy_price']} | {c['yield_pct']} | {c['roe']} | " + " | ".join(marks) + " |"
        )
    return "\n".join(lines) + "\n"


def _fetch_dividends(code: str, cache_dir: Path) -> pd.DataFrame | None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{code}.csv"
    if path.exists() and (time.time() - path.stat().st_mtime) / 86400 < CACHE_TTL_DAYS:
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股 Kanchi 红利复盘监控（T1–T5）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--holdings", help="持仓 CSV：code,name,cost,buy_price")
    parser.add_argument("--input", help="Kanchi SOP JSON（candidates[]）")
    parser.add_argument("--yield-floor", type=float, default=3.0)
    parser.add_argument("--cache-dir", default=str(DIV_CACHE_DIR))
    parser.add_argument("--gate-file", default=str(GATE_STATE_FILE))
    parser.add_argument("--no-gate", action="store_true")
    parser.add_argument("--fixture-dir", help="离线模式：snapshot/fundamentals/divs")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    holdings = load_holdings(
        Path(args.holdings) if args.holdings else None,
        Path(args.input) if args.input else None,
    )
    if not holdings:
        print("错误: 需要 --holdings 或 --input", file=sys.stderr)
        return 1

    queue: list[dict] = []
    if args.fixture_dir:
        fix = Path(args.fixture_dir)
        snapshot = pd.read_csv(fix / "snapshot.csv", dtype={"code": str}).set_index("code")
        fund = pd.read_csv(fix / "fundamentals.csv", dtype={"股票代码": str}).set_index("股票代码")
        for h in holdings:
            code = h["code"]
            if code not in snapshot.index:
                continue
            roe = float(fund.loc[code, "净资产收益率"]) if code in fund.index else None
            eps = float(fund.loc[code, "每股收益"]) if code in fund.index else None
            div_path = fix / "divs" / f"{code}.csv"
            yearly = parse_yearly(pd.read_csv(div_path)) if div_path.exists() else {}
            queue.append(
                evaluate_holding(
                    h,
                    float(snapshot.loc[code, "price"]),
                    roe,
                    eps,
                    yearly,
                    has_report=code in fund.index,
                    yield_floor=args.yield_floor,
                )
            )
    else:
        try:
            import akshare as ak
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-kanchi-dividend-review-monitor/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        import data_layer as dl

        today = datetime.now().strftime("%Y-%m-%d")
        raw = ak.stock_yjbb_em(date=latest_report_date(today))
        fund = {}
        for _, r in raw.iterrows():
            code = str(r.get("股票代码", "")).strip()
            if not code:
                continue
            fund[code] = (
                pd.to_numeric(r.get("净资产收益率"), errors="coerce"),
                pd.to_numeric(r.get("每股收益"), errors="coerce"),
            )
        snapshot = dl.get_snapshot().set_index("code")
        for h in holdings:
            code = h["code"]
            if code not in snapshot.index:
                print(f"警告: {code} 不在快照中，跳过", file=sys.stderr)
                continue
            div = _fetch_dividends(code, Path(args.cache_dir))
            if div is None:
                continue
            roe, eps = fund.get(code, (None, None))
            queue.append(
                evaluate_holding(
                    h,
                    float(snapshot.loc[code, "price"]),
                    None if pd.isna(roe) else float(roe),
                    None if pd.isna(eps) else float(eps),
                    parse_yearly(div),
                    has_report=code in fund,
                    yield_floor=args.yield_floor,
                )
            )

    gate = None
    if not args.no_gate:
        gate_file = Path(args.gate_file)
        if gate_file.exists():
            gate = json.loads(gate_file.read_text(encoding="utf-8"))

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(queue, date_str, args.yield_floor, gate)
    (out_dir / f"ashare_kanchi_review_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {"date": date_str, "yield_floor": args.yield_floor, "gate": gate, "queue": queue}
    (out_dir / f"ashare_kanchi_review_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_kanchi_review_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
