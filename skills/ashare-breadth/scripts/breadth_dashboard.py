"""A股市场宽度看板 CLI：MA20/50/200 上方占比、涨跌家数、新高新低、综合宽度分。

用法：
    # 在线：流动性样本（默认 500 只，按流通市值降序）
    python3 skills/ashare-breadth/scripts/breadth_dashboard.py --output-dir reports/

    # 只用本地缓存（不刷新，快）
    python3 skills/ashare-breadth/scripts/breadth_dashboard.py --cached-only

    # 离线 fixture
    python3 skills/ashare-breadth/scripts/breadth_dashboard.py \
        --fixture-dir <dir> --output-dir <dir>

输出：reports/ashare_breadth_YYYYMMDD.{md,json}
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
import breadth_math as bm

_REPO_ROOT = Path(__file__).resolve().parents[3]
_REPO_SCRIPTS = _REPO_ROOT / "scripts"
_ASHARE = _REPO_SCRIPTS / "ashare"
for p in (str(_ASHARE), str(_REPO_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

GATE_STATE_FILE = _REPO_ROOT / "data" / "ashare" / "market_gate.json"
BARS_DIR = _REPO_ROOT / "data" / "ashare" / "bars"
MIN_PRICE, MAX_PRICE, MIN_FLOAT_MV_YI, MIN_TURNOVER = 3.0, 300.0, 20.0, 0.5


def load_gate(gate_file: Path | None) -> dict | None:
    if gate_file and gate_file.exists():
        return json.loads(gate_file.read_text(encoding="utf-8"))
    return None


def _closes(path: Path) -> list[float] | None:
    try:
        df = pd.read_csv(path)
    except Exception:
        return None
    if "close" not in df.columns:
        return None
    values = pd.to_numeric(df["close"], errors="coerce").dropna().tolist()
    return values if len(values) >= 60 else None


def collect_bars_online(max_stocks: int, cached_only: bool) -> tuple[dict, dict, int]:
    """返回 (收盘序列, 元数据, 扫描数)。cached_only 时直接读本地缓存。"""
    import data_layer as dl

    if cached_only:
        meta: dict = {}
        series: dict = {}
        for path in BARS_DIR.glob("*.csv"):
            closes = _closes(path)
            if closes:
                series[path.stem] = closes
        return series, meta, len(series)

    snapshot = dl.get_snapshot()
    df = snapshot[~snapshot["is_index"]].copy()
    df = df[~df["name"].str.contains("ST|退", na=False)]
    df = df[df["price"].between(MIN_PRICE, MAX_PRICE)]
    df = df[df["float_mv_yi"] >= MIN_FLOAT_MV_YI]
    df = df[df["turnover_rate"] >= MIN_TURNOVER]
    df = df.sort_values("float_mv_yi", ascending=False).head(max_stocks)
    print(f"取样 {len(df)} 只，补日线缓存...", flush=True)
    res = dl.update_bars_cache(list(df["code"]), days=260)
    failed = set(res["failed"])
    series, meta = {}, {}
    for _, row in df.iterrows():
        if row["code"] in failed:
            continue
        closes = _closes(BARS_DIR / f"{row['code']}.csv")
        if closes:
            series[row["code"]] = closes
            meta[row["code"]] = row["name"]
    return series, meta, len(series)


def render_markdown(result: dict, gate: dict | None, date_str: str, source: str) -> str:
    lines = [f"# A股市场宽度（{date_str}）", ""]
    if gate:
        lines.append(f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）")
        lines.append("")
    comp = result["components"]
    lines += [
        f"宽度等级 **{result['level']}**（{result['score']}/100），样本 {result['count']} 只（{source}）。",
        "",
        "## 均线上方占比",
        "",
        "| 指标 | 数值 | 分值 |",
        "|---|---|---|",
        f"| MA20 上方 | {result['pct_above_ma20']}% | {comp['ma20']}/15 |",
        f"| MA50 上方 | {result['pct_above_ma50']}% | {comp['ma50']}/30 |",
        f"| MA200 上方 | {result['pct_above_ma200']}% | {comp['ma200']}/25 |",
        "",
        "## 涨跌与新高新低",
        "",
        "| 指标 | 数值 |",
        "|---|---|",
        f"| 上涨 / 下跌 / 平盘 | {result['advancers']} / {result['decliners']} / {result['unchanged']} |",
        f"| 涨跌比 | {result['ad_ratio']} |",
        f"| 52 周新高 / 新低 | {result['new_highs']} / {result['new_lows']} |",
        "",
        "> 宽度分 = MA20 15 + MA50 30 + MA200 25 + 涨跌比 15 + 新高新低 15。",
        "> 等级：STRONG ≥75 / NEUTRAL ≥50 / WEAK ≥30 / PANIC <30。",
    ]
    if gate:
        lines += [
            "",
            f"> 交叉检查：闸门 {gate['level']} vs 宽度 {result['level']}。"
            "两者背离时（如闸门 CAUTION 但宽度 STRONG），优先相信闸门的仓位纪律。",
        ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股市场宽度看板（均线上方占比+涨跌+新高新低）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--max-stocks", type=int, default=500)
    parser.add_argument("--cached-only", action="store_true", help="只读本地日线缓存，不刷新")
    parser.add_argument(
        "--gate-file", help="市场闸门 JSON；缺省自动找 data/ashare/market_gate.json"
    )
    parser.add_argument("--no-gate", action="store_true")
    parser.add_argument("--fixture-dir", help="离线模式：从该目录读 <code>.csv 日线")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    if args.fixture_dir:
        series = {}
        for path in sorted(Path(args.fixture_dir).glob("*.csv")):
            closes = _closes(path)
            if closes:
                series[path.stem] = closes
        source = "fixture"
    else:
        try:
            import akshare  # noqa: F401
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-breadth/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        series, _meta, _n = collect_bars_online(args.max_stocks, args.cached_only)
        source = "cached" if args.cached_only else f"top{args.max_stocks}"
    if not series:
        print("错误: 没有可用的日线数据", file=sys.stderr)
        return 1

    changes = []
    for closes in series.values():
        if len(closes) >= 2 and closes[-2] > 0:
            changes.append(closes[-1] / closes[-2] - 1)
    ad = bm.advance_decline(changes)
    nh = bm.new_high_low(series, n=250)
    pct20 = bm.pct_above_ma(series, 20)
    pct50 = bm.pct_above_ma(series, 50)
    pct200 = bm.pct_above_ma(series, 200)
    scored = bm.breadth_score(pct20, pct50, pct200, ad["ratio"], nh["new_highs"], nh["new_lows"])
    result = {
        "count": len(series),
        "pct_above_ma20": pct20,
        "pct_above_ma50": pct50,
        "pct_above_ma200": pct200,
        "advancers": ad["advancers"],
        "decliners": ad["decliners"],
        "unchanged": ad["unchanged"],
        "ad_ratio": ad["ratio"],
        "new_highs": nh["new_highs"],
        "new_lows": nh["new_lows"],
        **scored,
    }

    gate = None
    if not args.no_gate:
        gate_file = Path(args.gate_file) if args.gate_file else GATE_STATE_FILE
        gate = load_gate(gate_file)

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(result, gate, date_str, source)
    (out_dir / f"ashare_breadth_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {"date": date_str, "source": source, "gate": gate, **result}
    (out_dir / f"ashare_breadth_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_breadth_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
