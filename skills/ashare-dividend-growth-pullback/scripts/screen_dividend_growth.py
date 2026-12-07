"""A股红利成长回调筛选 CLI：分红 CAGR + 股息率 + RSI 回调。

用法：
    # 在线：大盘分红股取样（默认 150 只，按流通市值降序）
    python3 skills/ashare-dividend-growth-pullback/scripts/screen_dividend_growth.py \
        --output-dir reports/

    # 离线 fixture（divs/ + bars/ + snapshot.csv）
    python3 skills/ashare-dividend-growth-pullback/scripts/screen_dividend_growth.py \
        --fixture-dir <dir> --output-dir <dir>

输出：reports/ashare_div_growth_YYYYMMDD.{md,json}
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
import pullback_math as pm

_REPO_ROOT = Path(__file__).resolve().parents[3]
_REPO_SCRIPTS = _REPO_ROOT / "scripts"
_ASHARE = _REPO_SCRIPTS / "ashare"
for p in (str(_ASHARE), str(_REPO_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

GATE_STATE_FILE = _REPO_ROOT / "data" / "ashare" / "market_gate.json"
DIV_CACHE_DIR = _REPO_ROOT / "data" / "ashare" / "dividends"
CACHE_TTL_DAYS = 7
MIN_PRICE, MAX_PRICE, MIN_FLOAT_MV_YI = 3.0, 300.0, 50.0


def load_gate(gate_file: Path | None) -> dict | None:
    if gate_file and gate_file.exists():
        return json.loads(gate_file.read_text(encoding="utf-8"))
    return None


def parse_yearly(df: pd.DataFrame) -> dict[int, float]:
    """分红明细 → 按除权除息年份聚合每股分红（与分红筛选器同口径）。"""
    if df is None or df.empty:
        return {}
    work = df[(df["进度"] == "实施") & (df["除权除息日"].notna())].copy()
    if work.empty:
        return {}
    work["_year"] = pd.to_datetime(work["除权除息日"]).dt.year
    work["_dps"] = pd.to_numeric(work["派息"], errors="coerce").fillna(0.0) / 10.0
    grouped = work.groupby("_year")["_dps"].sum().round(4)
    return {int(y): float(v) for y, v in grouped.items() if v > 0}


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


def evaluate(
    code: str,
    name: str,
    price: float,
    yearly: dict[int, float],
    closes,
    min_growth: float = pm.MIN_GROWTH_PCT,
    min_yield: float = pm.MIN_YIELD_PCT,
    max_rsi: float = pm.MAX_RSI,
) -> dict | None:
    growth = pm.dividend_growth(yearly, years=2)
    latest_dps = yearly[max(yearly)] if yearly else None
    yield_pct = round(latest_dps / price * 100, 2) if latest_dps and price > 0 else None
    rsi_value = pm.rsi(closes) if closes is not None else None
    if not pm.passes(growth, yield_pct, rsi_value, min_growth, min_yield, max_rsi):
        return None
    scored = pm.score(growth, yield_pct, rsi_value)
    return {
        "code": code,
        "name": name,
        "price": price,
        "dps_latest": latest_dps,
        "growth_pct": growth,
        "yield_pct": yield_pct,
        "rsi": rsi_value,
        **scored,
    }


def render_markdown(cands: list[dict], gate: dict | None, date_str: str, scanned: int) -> str:
    lines = [f"# A股红利成长回调报告（{date_str}）", ""]
    if gate:
        lines.append(f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）")
        lines.append("")
    lines += [
        f"扫描 {scanned} 只，入选 {len(cands)} 只。"
        "筛选：分红 2 年 CAGR ≥10%、股息率 ≥1.5%、RSI14 ≤45。",
        "",
        "| 代码 | 名称 | 现价 | 分红CAGR% | 股息率% | RSI | 等级 | 总分 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for c in sorted(cands, key=lambda x: -x["total"]):
        lines.append(
            f"| {c['code']} | {c['name']} | {c['price']} | {c['growth_pct']} "
            f"| {c['yield_pct']} | {c['rsi']} | {c['grade']} | {c['total']} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股红利成长回调（分红CAGR+股息率+RSI）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--max-candidates", type=int, default=150)
    parser.add_argument("--min-growth", type=float, default=pm.MIN_GROWTH_PCT)
    parser.add_argument("--min-yield", type=float, default=pm.MIN_YIELD_PCT)
    parser.add_argument("--max-rsi", type=float, default=pm.MAX_RSI)
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--cache-dir", default=str(DIV_CACHE_DIR))
    parser.add_argument(
        "--gate-file", help="市场闸门 JSON；缺省自动找 data/ashare/market_gate.json"
    )
    parser.add_argument("--no-gate", action="store_true")
    parser.add_argument("--fixture-dir", help="离线模式：divs/ + bars/ + snapshot.csv")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    cands: list[dict] = []
    scanned = 0
    if args.fixture_dir:
        fix = Path(args.fixture_dir)
        snapshot = pd.read_csv(fix / "snapshot.csv", dtype={"code": str})
        for _, row in snapshot.iterrows():
            code = row["code"]
            div_path = fix / "divs" / f"{code}.csv"
            if not div_path.exists():
                continue
            closes = None
            bars_path = fix / "bars" / f"{code}.csv"
            if bars_path.exists():
                bars = pd.read_csv(bars_path)
                closes = pd.to_numeric(bars["close"], errors="coerce").dropna().to_numpy(float)
            scanned += 1
            r = evaluate(
                code,
                row["name"],
                float(row["price"]),
                parse_yearly(pd.read_csv(div_path)),
                closes,
                args.min_growth,
                args.min_yield,
                args.max_rsi,
            )
            if r:
                cands.append(r)
    else:
        try:
            import akshare  # noqa: F401
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-dividend-growth-pullback/requirements.txt",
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
        df = df.sort_values("float_mv_yi", ascending=False).head(args.max_candidates)
        print(f"取样 {len(df)} 只，补日线与分红明细...", flush=True)
        res = dl.update_bars_cache(list(df["code"]), days=120)
        failed = set(res["failed"])
        for i, (_, row) in enumerate(df.iterrows(), 1):
            if row["code"] in failed:
                continue
            div = _fetch_dividends(row["code"], Path(args.cache_dir), args.refresh)
            if div is None:
                continue
            bars = dl.get_daily_bars(row["code"])
            closes = pd.to_numeric(bars["close"], errors="coerce").dropna().to_numpy(float)
            scanned += 1
            r = evaluate(
                row["code"],
                row["name"],
                float(row["price"]),
                parse_yearly(div),
                closes,
                args.min_growth,
                args.min_yield,
                args.max_rsi,
            )
            if r:
                cands.append(r)
            if i % 50 == 0:
                print(f"  进度 {i}/{len(df)}...", flush=True)

    gate = None
    if not args.no_gate:
        gate_file = Path(args.gate_file) if args.gate_file else GATE_STATE_FILE
        gate = load_gate(gate_file)

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(cands, gate, date_str, scanned)
    (out_dir / f"ashare_div_growth_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {"date": date_str, "scanned": scanned, "gate": gate, "candidates": cands}
    (out_dir / f"ashare_div_growth_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_div_growth_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
