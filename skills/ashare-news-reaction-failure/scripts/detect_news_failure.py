"""A股「利好不涨」检测 CLI（Shapiro 第 2 步的 A 股近似）。

事件 = 业绩公告（净利同比 ≥ 门槛）；拥挤度代理 = 事件前 60 日涨幅；
利好不涨 = 拥挤 + 事件日跑输基准（超额 ≤0）。

用法：
    python3 skills/ashare-news-reaction-failure/scripts/detect_news_failure.py --output-dir reports/
    python3 skills/ashare-news-reaction-failure/scripts/detect_news_failure.py \
        --fixture-dir <dir> --output-dir <dir>

输出：reports/ashare_news_failure_YYYYMMDD.{md,json}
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
import failure_math as fm

_REPO_ROOT = Path(__file__).resolve().parents[3]
_REPO_SCRIPTS = _REPO_ROOT / "scripts"
_ASHARE = _REPO_SCRIPTS / "ashare"
for p in (str(_ASHARE), str(_REPO_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

GATE_STATE_FILE = _REPO_ROOT / "data" / "ashare" / "market_gate.json"
BENCHMARK_SYMBOL = "sh000300"
_REPORT_PERIODS = ((12, 31, 120), (9, 30, 31), (6, 30, 62), (3, 31, 30))
MIN_PRICE, MAX_PRICE, MIN_FLOAT_MV_YI, MIN_TURNOVER = 3.0, 300.0, 20.0, 0.5


def latest_report_date(today: str) -> str:
    d = pd.Timestamp(today)
    for month, day, lag in _REPORT_PERIODS:
        cand = pd.Timestamp(year=d.year, month=month, day=day)
        if cand + pd.Timedelta(days=lag) <= d:
            return cand.strftime("%Y%m%d")
    return pd.Timestamp(year=d.year - 1, month=9, day=30).strftime("%Y%m%d")


def event_index(bars: pd.DataFrame, announce_date: str) -> int | None:
    dates = pd.to_datetime(bars["date"])
    after = dates > pd.Timestamp(announce_date)
    return int(after.to_numpy().argmax()) if after.any() else None


def _bench_gain(
    bench: pd.DataFrame, prev_date: pd.Timestamp, event_date: pd.Timestamp
) -> float | None:
    df = bench.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.set_index("date")["close"].astype(float)
    try:
        prev = float(df.loc[prev_date])
        cur = float(df.loc[event_date])
    except KeyError:
        return None
    return (cur / prev - 1) * 100 if prev > 0 else None


def evaluate(
    event: dict, bars: pd.DataFrame, bench: pd.DataFrame, min_surprise: float
) -> dict | None:
    yoy = event.get("earnings_yoy")
    if yoy is None or yoy < min_surprise:
        return None
    idx = event_index(bars, event["announce_date"])
    if idx is None or idx < 61:
        return None
    closes = pd.to_numeric(bars["close"], errors="coerce").to_numpy(float)
    prev_close = closes[idx - 1]
    if prev_close <= 0:
        return None
    stock_gain = (closes[idx] / prev_close - 1) * 100
    dates = pd.to_datetime(bars["date"])
    bench_gain = _bench_gain(bench, dates.iloc[idx - 1], dates.iloc[idx])
    if bench_gain is None:
        return None
    excess = fm.excess_return(stock_gain, bench_gain)
    run_up = fm.pre_run_up(closes[:idx], days=60)
    if run_up is None:
        return None
    if not fm.is_failure(crowded=False, excess=excess, run_up_pct=run_up):
        return None
    negative_candle = float(bars["close"].iloc[idx]) < float(bars["open"].iloc[idx])
    scored = fm.score_failure(run_up, excess, negative_candle)
    return {
        "code": event["code"],
        "name": event.get("name", ""),
        "announce_date": event["announce_date"],
        "event_date": str(dates.iloc[idx].date()),
        "earnings_yoy": yoy,
        "run_up_pct": run_up,
        "stock_gain_pct": round(stock_gain, 2),
        "bench_gain_pct": round(bench_gain, 2),
        "excess_pct": excess,
        "negative_candle": negative_candle,
        "signal": "FAILURE",
        **scored,
    }


def render_markdown(cands: list[dict], gate: dict | None, date_str: str) -> str:
    lines = [f"# A股「利好不涨」检测（{date_str}）", ""]
    if gate:
        lines += [f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）", ""]
    lines += [
        f"> 事件：业绩公告净利同比 ≥ 门槛；拥挤度 = 前 60 日涨幅；"
        f"利好不涨 = 拥挤且事件日跑输基准。命中 {len(cands)} 只。",
        "",
        "| 代码 | 名称 | 等级 | 总分 | 公告日 | 前60日% | 当日% | 基准% | 超额% | 阴线 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in sorted(cands, key=lambda x: -x["total"]):
        lines.append(
            f"| {c['code']} | {c['name']} | {c['grade']} | {c['total']} "
            f"| {c['announce_date']} | {c['run_up_pct']} | {c['stock_gain_pct']} "
            f"| {c['bench_gain_pct']} | {c['excess_pct']} "
            f"| {'是' if c['negative_candle'] else '否'} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股利好不涨检测（逆向链路第 2 步）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--lookback-days", type=int, default=10)
    parser.add_argument("--min-surprise", type=float, default=30.0)
    parser.add_argument("--max-candidates", type=int, default=300)
    parser.add_argument("--gate-file", default=str(GATE_STATE_FILE))
    parser.add_argument("--no-gate", action="store_true")
    parser.add_argument("--fixture-dir", help="离线模式：fundamentals/snapshot/bars/benchmark")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    today = datetime.now().strftime("%Y-%m-%d")
    cands: list[dict] = []
    if args.fixture_dir:
        fix = Path(args.fixture_dir)
        fund = pd.read_csv(fix / "fundamentals.csv", dtype={"股票代码": str})
        snapshot = pd.read_csv(fix / "snapshot.csv", dtype={"code": str})
        bench = pd.read_csv(fix / "benchmark.csv")
        for _, row in snapshot.iterrows():
            code = row["code"]
            match = fund[fund["股票代码"] == code]
            if match.empty:
                continue
            ev = match.iloc[0]
            bars_path = fix / "bars" / f"{code}.csv"
            if not bars_path.exists():
                continue
            event = {
                "code": code,
                "name": row["name"],
                "earnings_yoy": float(ev["净利润-同比增长"]),
                "announce_date": str(ev["最新公告日期"]),
            }
            r = evaluate(event, pd.read_csv(bars_path), bench, args.min_surprise)
            if r:
                cands.append(r)
    else:
        try:
            import akshare as ak
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-news-reaction-failure/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        import data_layer as dl

        try:
            raw = ak.stock_yjbb_em(date=latest_report_date(today))
        except Exception as exc:
            print(f"错误: 业绩报表拉取失败（{exc}）", file=sys.stderr)
            return 1
        try:
            bench = ak.stock_zh_index_daily_tx(symbol=BENCHMARK_SYMBOL)
        except Exception as exc:
            print(f"错误: 基准指数获取失败（{exc}）", file=sys.stderr)
            return 1
        snapshot = dl.get_snapshot().set_index("code")
        pool = []
        for _, r in raw.iterrows():
            code = str(r.get("股票代码", "")).strip()
            if not code or code not in snapshot.index:
                continue
            announce = str(r.get("最新公告日期", ""))
            try:
                yoy = float(r.get("净利润-同比增长"))
            except (TypeError, ValueError):
                continue
            if yoy < args.min_surprise:
                continue
            if not (
                pd.Timestamp(today) - pd.Timedelta(days=args.lookback_days)
                <= pd.Timestamp(announce)
                <= pd.Timestamp(today)
            ):
                continue
            pool.append(
                {
                    "code": code,
                    "name": snapshot.loc[code, "name"],
                    "earnings_yoy": yoy,
                    "announce_date": announce,
                }
            )
        pool.sort(key=lambda p: -p["earnings_yoy"])
        pool = pool[: args.max_candidates]
        print(f"评估 {len(pool)} 个公告事件...", flush=True)
        res = dl.update_bars_cache([p["code"] for p in pool])
        failed = set(res["failed"])
        for p in pool:
            if p["code"] in failed:
                continue
            row = snapshot.loc[p["code"]]
            if not (MIN_PRICE <= float(row["price"]) <= MAX_PRICE):
                continue
            if float(row["float_mv_yi"]) < MIN_FLOAT_MV_YI:
                continue
            if float(row["turnover_rate"]) < MIN_TURNOVER:
                continue
            r = evaluate(p, dl.get_daily_bars(p["code"]), bench, args.min_surprise)
            if r:
                cands.append(r)

    gate = None
    if not args.no_gate:
        gate_file = Path(args.gate_file)
        if gate_file.exists():
            gate = json.loads(gate_file.read_text(encoding="utf-8"))

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(cands, gate, date_str)
    (out_dir / f"ashare_news_failure_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {"date": date_str, "gate": gate, "candidates": cands}
    (out_dir / f"ashare_news_failure_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_news_failure_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
