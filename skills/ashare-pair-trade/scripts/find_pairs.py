"""A股配对交易筛选 CLI：相关性 + 协整 + 价差 z 分 + 半衰期。

用法：
    # 在线：快照粗筛流动性池 → 日线缓存 → 两两筛选
    python3 skills/ashare-pair-trade/scripts/find_pairs.py --output-dir reports/

    # 单对深度分析
    python3 skills/ashare-pair-trade/scripts/find_pairs.py --analyze 601398 601288

    # 离线 fixture
    python3 skills/ashare-pair-trade/scripts/find_pairs.py --fixture-dir <dir> --output-dir <dir>

输出：reports/ashare_pairs_YYYYMMDD.{md,json}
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
import pair_math as pm

_REPO_ROOT = Path(__file__).resolve().parents[3]
_REPO_SCRIPTS = _REPO_ROOT / "scripts"
_ASHARE = _REPO_SCRIPTS / "ashare"
for p in (str(_ASHARE), str(_REPO_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

GATE_STATE_FILE = _REPO_ROOT / "data" / "ashare" / "market_gate.json"
MIN_PRICE, MAX_PRICE, MIN_FLOAT_MV_YI, MIN_TURNOVER = 3.0, 300.0, 50.0, 1.0


def load_gate(gate_file: Path | None) -> dict | None:
    if gate_file and gate_file.exists():
        return json.loads(gate_file.read_text(encoding="utf-8"))
    return None


def coarse_filter(snapshot: pd.DataFrame, pool_size: int) -> pd.DataFrame:
    """流动性池：非 ST、价 3-300、流通市值≥50亿、换手≥1%，按流通市值降序。"""
    df = snapshot[~snapshot["is_index"]].copy()
    df = df[~df["name"].str.contains("ST|退", na=False)]
    df = df[df["price"].between(MIN_PRICE, MAX_PRICE)]
    df = df[df["float_mv_yi"] >= MIN_FLOAT_MV_YI]
    df = df[df["turnover_rate"] >= MIN_TURNOVER]
    return df.sort_values("float_mv_yi", ascending=False).head(pool_size)


def render_markdown(
    pairs: list[dict], gate: dict | None, date_str: str, mode: str, pool_n: int
) -> str:
    title = "单对分析" if mode == "analyze" else f"配对筛选（池 {pool_n} 只）"
    lines = [f"# A股配对交易报告（{date_str}）— {title}", ""]
    if gate:
        lines.append(f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）")
        lines.append("")
    lines += [
        "> 价差 = ln(A) − β·ln(B)；信号基于价差 z 分（|z|≥2 触发）。",
        "> ADF 为简化滞后 0 期检验，阈值 −3.0；半衰期按交易日。",
        "",
        "| A | B | 相关 | β | 价差z | 半衰期(日) | ADF t | 信号 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for p in pairs:
        hl = f"{p['half_life']}" if p["half_life"] is not None else "-"
        lines.append(
            f"| {p['a']} | {p['b']} | {p['corr']} | {p['hedge_ratio']} "
            f"| {p['spread_z']} | {hl} | {p['adf_tstat']} | {p['signal']} |"
        )
    return "\n".join(lines) + "\n"


def _load_close_map(bars_dir: Path) -> dict[str, np.ndarray]:
    out: dict[str, np.ndarray] = {}
    for path in sorted(bars_dir.glob("*.csv")):
        code = path.stem
        if code.startswith("_"):
            continue
        df = pd.read_csv(path)
        if "close" not in df.columns:
            continue
        closes = pd.to_numeric(df["close"], errors="coerce").dropna().to_numpy(float)
        if len(closes) >= pm.MIN_LEN:
            out[code] = closes
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股配对交易筛选（相关性+协整+价差z分）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--pool-size", type=int, default=250)
    parser.add_argument("--min-corr", type=float, default=0.7)
    parser.add_argument("--max-pairs", type=int, default=30)
    parser.add_argument("--min-half-life", type=float, default=0.5)
    parser.add_argument("--max-half-life", type=float, default=60.0)
    parser.add_argument("--entry-z", type=float, default=2.0)
    parser.add_argument("--analyze", nargs=2, metavar=("CODE_A", "CODE_B"), help="单对深度分析")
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

    gate = None
    if not args.no_gate:
        gate_file = Path(args.gate_file) if args.gate_file else GATE_STATE_FILE
        gate = load_gate(gate_file)

    mode = "analyze" if args.analyze else "screen"
    pairs: list[dict] = []
    pool_n = 0

    if args.fixture_dir:
        price_map = _load_close_map(Path(args.fixture_dir))
        pool_n = len(price_map)
    else:
        try:
            import akshare  # noqa: F401
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-pair-trade/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        import data_layer as dl

        snapshot = dl.get_snapshot()
        if snapshot.empty:
            print("错误: 快照为空", file=sys.stderr)
            return 1
        if args.analyze:
            codes = args.analyze
        else:
            codes = list(coarse_filter(snapshot, args.pool_size)["code"])
        print(f"补日线缓存（{len(codes)} 只）...", flush=True)
        res = dl.update_bars_cache(codes, days=250)
        price_map = {}
        for code in codes:
            if code in set(res["failed"]):
                continue
            bars = dl.get_daily_bars(code)
            closes = pd.to_numeric(bars["close"], errors="coerce").dropna().to_numpy(float)
            if len(closes) >= pm.MIN_LEN:
                price_map[code] = closes
        pool_n = len(price_map)

    if mode == "analyze":
        a, b = args.analyze
        if a not in price_map or b not in price_map:
            print(f"错误: 缺少 {a} 或 {b} 的日线数据", file=sys.stderr)
            return 1
        la, lb = price_map[a], price_map[b]
        n = min(len(la), len(lb))
        corr = float(np.corrcoef(np.log(la[-n:]), np.log(lb[-n:]))[0, 1])
        m = pm.analyze_pair(la[-n:], lb[-n:])
        pairs.append(
            {
                "a": a,
                "b": b,
                "corr": round(corr, 3),
                **m,
                "signal": pm.zscore_signal(m["spread_z"], args.entry_z),
            }
        )
    else:
        raw = pm.screen_pairs(
            price_map,
            min_corr=args.min_corr,
            min_half_life=args.min_half_life,
            max_half_life=args.max_half_life,
        )
        for p in raw[: args.max_pairs]:
            p["signal"] = pm.zscore_signal(p["spread_z"], args.entry_z)
            pairs.append(p)

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(pairs, gate, date_str, mode, pool_n)
    (out_dir / f"ashare_pairs_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {"date": date_str, "mode": mode, "pool_size": pool_n, "gate": gate, "pairs": pairs}
    (out_dir / f"ashare_pairs_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_pairs_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
