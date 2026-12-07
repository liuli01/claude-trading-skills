"""A股 ETF 轮动排名 CLI：宽基/行业/风格/债券/黄金/跨境 ETF 的强弱与攻防轮动。

用法：
    python3 skills/ashare-etf-rotation/scripts/rank_etfs.py --output-dir reports/
    python3 skills/ashare-etf-rotation/scripts/rank_etfs.py \
        --fixture-dir <dir> --output-dir <dir>

输出：reports/ashare_etf_rotation_YYYYMMDD.{md,json}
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
import etf_math as em

_REPO_ROOT = Path(__file__).resolve().parents[3]
CACHE_DIR = _REPO_ROOT / "data" / "ashare" / "etf_bars"
GATE_STATE_FILE = _REPO_ROOT / "data" / "ashare" / "market_gate.json"
BENCHMARK = "510300"
CACHE_TTL_SECONDS = 86400

POOL = [
    {"code": "510300", "name": "沪深300ETF", "bucket": "neutral", "category": "宽基"},
    {"code": "510050", "name": "上证50ETF", "bucket": "neutral", "category": "宽基"},
    {"code": "510500", "name": "中证500ETF", "bucket": "offensive", "category": "宽基"},
    {"code": "512100", "name": "中证1000ETF", "bucket": "offensive", "category": "宽基"},
    {"code": "159915", "name": "创业板ETF", "bucket": "offensive", "category": "宽基"},
    {"code": "588000", "name": "科创50ETF", "bucket": "offensive", "category": "宽基"},
    {"code": "512800", "name": "银行ETF", "bucket": "defensive", "category": "行业"},
    {"code": "512690", "name": "酒ETF", "bucket": "neutral", "category": "行业"},
    {"code": "512010", "name": "医药ETF", "bucket": "neutral", "category": "行业"},
    {"code": "512480", "name": "半导体ETF", "bucket": "offensive", "category": "行业"},
    {"code": "515030", "name": "新能源车ETF", "bucket": "offensive", "category": "行业"},
    {"code": "515790", "name": "光伏ETF", "bucket": "offensive", "category": "行业"},
    {"code": "512660", "name": "军工ETF", "bucket": "offensive", "category": "行业"},
    {"code": "512880", "name": "证券ETF", "bucket": "offensive", "category": "行业"},
    {"code": "512200", "name": "房地产ETF", "bucket": "defensive", "category": "行业"},
    {"code": "515220", "name": "煤炭ETF", "bucket": "defensive", "category": "行业"},
    {"code": "510880", "name": "红利ETF", "bucket": "defensive", "category": "风格"},
    {"code": "512890", "name": "红利低波ETF", "bucket": "defensive", "category": "风格"},
    {"code": "511010", "name": "国债ETF", "bucket": "defensive", "category": "债券"},
    {"code": "518880", "name": "黄金ETF", "bucket": "defensive", "category": "黄金"},
    {"code": "513100", "name": "纳指ETF", "bucket": "offensive", "category": "跨境"},
    {"code": "513180", "name": "恒生科技ETF", "bucket": "offensive", "category": "跨境"},
    {"code": "513050", "name": "中概互联ETF", "bucket": "offensive", "category": "跨境"},
]


def _load_json(path: Path | None) -> dict | None:
    if path and path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def _etf_symbol(code: str) -> str:
    return ("sh" if code.startswith("5") else "sz") + code


def _cached_history(code: str, ak) -> pd.DataFrame | None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / f"{code}.csv"
    if path.exists() and (time.time() - path.stat().st_mtime) < CACHE_TTL_SECONDS:
        try:
            df = pd.read_csv(path)
            df["date"] = pd.to_datetime(df["date"])
            return df
        except Exception:
            pass
    try:
        df = ak.fund_etf_hist_sina(symbol=_etf_symbol(code))
    except Exception as exc:
        print(f"警告: {code} ETF 历史获取失败（{exc}）", file=sys.stderr)
        return None
    if df is None or df.empty:
        return None
    df["date"] = pd.to_datetime(df["date"])
    df.sort_values("date").to_csv(path, index=False)
    return df


def build_rows(histories: dict[str, pd.DataFrame]) -> list[dict]:
    bench = histories.get(BENCHMARK)
    bench_r60 = None
    if bench is not None and len(bench) >= 61:
        c = bench["close"].to_numpy(float)
        bench_r60 = (c[-1] / c[-61] - 1) * 100 if c[-61] > 0 else None
    rows = []
    for item in POOL:
        df = histories.get(item["code"])
        if df is None or len(df) < 61:
            continue
        m = em.metrics(df["close"].to_numpy(float))
        if not m:
            continue
        excess = (
            round(m["r60"] - bench_r60, 2)
            if (m["r60"] is not None and bench_r60 is not None)
            else None
        )
        rows.append(
            {
                "code": item["code"],
                "name": item["name"],
                "bucket": item["bucket"],
                "category": item["category"],
                "signal": em.classify(m["r20"], m["above_ma20"], m["above_ma50"], m["r60"]),
                "excess60": excess,
                **m,
            }
        )
    return em.rank(rows)


def render_markdown(ranked: list[dict], rotation: dict, gate: dict | None, date_str: str) -> str:
    lines = [f"# A股 ETF 轮动排名（{date_str}）", ""]
    if gate:
        lines += [f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）", ""]
    if rotation.get("spread") is not None:
        lines += [
            f"**攻防轮动：{rotation['regime']}**"
            f"（进攻 {rotation['offensive_r20']}% vs 防御 {rotation['defensive_r20']}%，"
            f"差 {rotation['spread']:+.2f}%）",
            "",
        ]
    lines += [
        "| 排名 | 代码 | 名称 | 类别 | 信号 | 20日% | 60日% | 60日超额% | 距52周高% | MA50 | 得分 |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(ranked, 1):
        lines.append(
            f"| {i} | {r['code']} | {r['name']} | {r['category']} | {r['signal']} "
            f"| {r['r20']} | {r['r60']} | {r['excess60']} | {r['drawdown_from_high']} "
            f"| {'上' if r['above_ma50'] else '下'} | {r['score']} |"
        )
    lines += [
        "",
        "> 信号：LEADING（20日>0 且站上 MA20/MA50）/ EMERGING（20日>0 未站上 MA50）/ "
        "FADING（20日≤0、60日>0）/ WEAK。ETF 免印花税，交易成本低于个股。",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="A股 ETF 轮动排名（宽基/行业/风格/债券/黄金/跨境）"
    )
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--gate-file", default=str(GATE_STATE_FILE))
    parser.add_argument("--no-gate", action="store_true")
    parser.add_argument("--codes", nargs="*", help="只评估指定 ETF 代码")
    parser.add_argument("--fixture-dir", help="离线模式：bars/<code>.csv")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    histories: dict[str, pd.DataFrame] = {}
    if args.fixture_dir:
        bars_dir = Path(args.fixture_dir) / "bars"
        for item in POOL:
            path = bars_dir / f"{item['code']}.csv"
            if path.exists():
                df = pd.read_csv(path)
                df["date"] = pd.to_datetime(df["date"])
                histories[item["code"]] = df.sort_values("date")
    else:
        try:
            import akshare as ak
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-etf-rotation/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        wanted = args.codes or [p["code"] for p in POOL]
        if BENCHMARK not in wanted:
            wanted = [BENCHMARK] + list(wanted)
        print(f"拉取 {len(wanted)} 只 ETF 历史...", flush=True)
        for code in wanted:
            df = _cached_history(code, ak)
            if df is not None:
                histories[code] = df

    if args.codes:
        allowed = set(args.codes) | {BENCHMARK}
        histories = {k: v for k, v in histories.items() if k in allowed}

    ranked = build_rows(histories)
    if not ranked:
        print("错误: 没有可用的 ETF 历史数据", file=sys.stderr)
        return 1
    rotation = em.rotation(ranked)
    gate = None if args.no_gate else _load_json(Path(args.gate_file))

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(ranked, rotation, gate, date_str)
    (out_dir / f"ashare_etf_rotation_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {"date": date_str, "gate": gate, "rotation": rotation, "etfs": ranked}
    (out_dir / f"ashare_etf_rotation_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_etf_rotation_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
