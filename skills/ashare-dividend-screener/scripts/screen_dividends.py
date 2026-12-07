"""A股分红筛选器 CLI：连续多年分红 + 股息率筛选，A/B/C 分级。

用法：
    # 在线模式：快照粗筛 → 逐只拉分红明细（本地缓存 7 天）
    python3 skills/ashare-dividend-screener/scripts/screen_dividends.py --output-dir reports/

    # 离线冒烟
    python3 skills/ashare-dividend-screener/scripts/screen_dividends.py \
        --fixture-dir <dir> --meta-file <csv> --output-dir <dir>

输出：reports/ashare_dividend_YYYYMMDD.{md,json}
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
import dividend_analyzer as da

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


def coarse_filter(snapshot: pd.DataFrame) -> pd.DataFrame:
    """分红标的粗筛：非 ST、价格区间、流通市值下限（分红股多为大盘）。"""
    df = snapshot[~snapshot["is_index"]].copy()
    df = df[~df["name"].str.contains("ST|退", na=False)]
    df = df[df["price"].between(MIN_PRICE, MAX_PRICE)]
    df = df[df["float_mv_yi"] >= MIN_FLOAT_MV_YI]
    return df.sort_values("float_mv_yi", ascending=False)


def _fetch_dividends(code: str, cache_dir: Path, refresh: bool = False) -> pd.DataFrame | None:
    """带 7 天本地缓存的分红明细拉取。"""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{code}.csv"
    if path.exists() and not refresh:
        age_days = (time.time() - path.stat().st_mtime) / 86400
        if age_days < CACHE_TTL_DAYS:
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
    div_df: pd.DataFrame,
    as_of_year: int,
    extra: dict | None = None,
) -> dict:
    yearly = da.parse_yearly_dividends(div_df)
    metrics = da.compute_metrics(yearly, price, as_of_year)
    cand = {"code": code, "name": name, "price": price, **metrics}
    if extra:
        cand.update(extra)
    return cand


def render_markdown(cands: list[dict], gate: dict | None, date_str: str, scanned: int) -> str:
    lines = [f"# A股分红筛选报告（{date_str}）", ""]
    if gate:
        lines.append(f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）")
        lines.append("")
    lines += [
        f"扫描 {scanned} 只，入选 {len(cands)} 只。",
        "",
        "| 代码 | 名称 | 现价 | 股息率% | 连续年数 | 每股分红 | 增长% | 评级 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for c in sorted(cands, key=lambda x: -(x["yield_pct"] or 0)):
        growth = f"{c['growth_pct']}" if c["growth_pct"] is not None else "-"
        lines.append(
            f"| {c['code']} | {c['name']} | {c['price']} | {c['yield_pct']} "
            f"| {c['streak']} | {c['dps_latest']} | {growth} | {c['grade']} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股分红筛选器（连续分红 + 股息率，A/B/C 分级）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--min-yield", type=float, default=da.MIN_YIELD_PCT)
    parser.add_argument("--min-streak", type=int, default=da.MIN_STREAK)
    parser.add_argument("--max-candidates", type=int, default=200)
    parser.add_argument("--codes", nargs="*", help="调试用：只筛指定代码")
    parser.add_argument("--refresh", action="store_true", help="忽略分红缓存强制重拉")
    parser.add_argument("--cache-dir", default=str(DIV_CACHE_DIR))
    parser.add_argument("--gate-file", help="市场闸门 JSON；缺省自动找 reports/gate_state.json")
    parser.add_argument("--no-gate", action="store_true", help="不读取市场闸门状态")
    parser.add_argument("--fixture-dir", help="离线模式：从该目录读 <code>.csv 分红明细")
    parser.add_argument("--meta-file", help="离线模式配套：code/name/price/float_mv_yi/pe_ttm CSV")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    as_of_year = datetime.now().year
    candidates: list[dict] = []
    scanned = 0

    if args.fixture_dir:
        meta = pd.read_csv(args.meta_file, dtype={"code": str})
        for _, row in meta.iterrows():
            path = Path(args.fixture_dir) / f"{row['code']}.csv"
            div_df = pd.read_csv(path) if path.exists() else pd.DataFrame()
            scanned += 1
            cand = evaluate(
                row["code"],
                row["name"],
                float(row["price"]),
                div_df,
                as_of_year,
                extra={"float_mv_yi": row.get("float_mv_yi"), "pe_ttm": row.get("pe_ttm")},
            )
            candidates.append(cand)
    else:
        try:
            import akshare  # noqa: F401  # 显式探针，缺失时 exit 2
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-dividend-screener/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        import data_layer as dl

        snapshot = dl.get_snapshot()
        if snapshot.empty:
            print("错误: 快照为空", file=sys.stderr)
            return 1
        if args.codes:
            universe = snapshot[snapshot["code"].isin(set(args.codes))]
        else:
            universe = coarse_filter(snapshot).head(args.max_candidates)
        print(f"粗筛取样 {len(universe)} 只，逐只拉取分红明细...", flush=True)
        for i, (_, row) in enumerate(universe.iterrows(), 1):
            scanned += 1
            div_df = _fetch_dividends(row["code"], Path(args.cache_dir), args.refresh)
            if div_df is None:
                continue
            cand = evaluate(
                row["code"],
                row["name"],
                float(row["price"]),
                div_df,
                as_of_year,
                extra={"float_mv_yi": row.get("float_mv_yi"), "pe_ttm": row.get("pe_ttm")},
            )
            candidates.append(cand)
            if i % 50 == 0:
                print(f"  进度 {i}/{len(universe)}...", flush=True)

    # 按 CLI 阈值过滤并分级
    passed = [c for c in candidates if da.passes_filters(c, args.min_yield, args.min_streak)]
    for c in passed:
        c["grade"] = da.grade(c)

    gate = None
    if not args.no_gate:
        gate_file = Path(args.gate_file) if args.gate_file else GATE_STATE_FILE
        gate = load_gate(gate_file)

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(passed, gate, date_str, scanned)
    (out_dir / f"ashare_dividend_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {
        "date": date_str,
        "scanned": scanned,
        "params": {"min_yield": args.min_yield, "min_streak": args.min_streak},
        "gate": gate,
        "candidates": passed,
    }
    (out_dir / f"ashare_dividend_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_dividend_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
