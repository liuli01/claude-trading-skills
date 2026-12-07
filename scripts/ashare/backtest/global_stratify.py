"""外盘分层过滤验证：信号事件按当日外盘合成状态分层，评估过滤效果。

输入：
- 信号事件 CSV（data/ashare/backtest/signal_events_*.csv），gap=10 去重
- global_replay 输出的 global_signal_daily.csv
- 回测股票池日线（data/ashare/backtest/hs300/bars/）→ forward 收益 + 等权基准

输出：分层超额统计 + 过滤模拟（只保留 RISK_ON/NEUTRAL 日买入 vs 全样本）。

用法：
    python3 scripts/ashare/backtest/global_stratify.py --output-dir reports/
"""

from __future__ import annotations

import argparse
import glob
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stats  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = REPO_ROOT / "data" / "ashare" / "backtest"
BARS_DIR = DATA_DIR / "hs300" / "bars"
DEFAULT_DAILY = DATA_DIR / "global_signal_daily.csv"
SOURCES = ("momentum", "stockbee", "vcp")
SOURCE_NAME = {"momentum": "动量筛选", "stockbee": "Stockbee 信号", "vcp": "VCP 筛选"}
HORIZONS = stats.HORIZONS
RISK_STATES = ("RISK_ON", "NEUTRAL", "CAUTIOUS", "SELL_BIAS")
KEEP_STATES = ("RISK_ON", "NEUTRAL")


def _load_bars(bars_dir: Path = BARS_DIR) -> dict[str, pd.DataFrame]:
    bars_map: dict = {}
    for p in bars_dir.glob("*.csv"):
        df = pd.read_csv(p)
        df["date"] = pd.to_datetime(df["date"])
        bars_map[p.stem] = df.sort_values("date").reset_index(drop=True)
    return bars_map


def _dedup(events: pd.DataFrame, gap: int = 10) -> pd.DataFrame:
    """同一 (code, source) 在 gap 个交易日内连续命中视为同簇，只留首次。"""
    keep_idx: list[int] = []
    for (_, _), grp in events.groupby(["code", "source"], sort=False):
        grp = grp.sort_values("idx")
        last = None
        for row_idx, row in grp.iterrows():
            if last is None or row["idx"] - last > gap:
                keep_idx.append(row_idx)
                last = row["idx"]
    return events.loc[keep_idx].sort_index()


def attach_signals(events: pd.DataFrame, daily: pd.DataFrame) -> pd.DataFrame:
    """把逐日外盘信号 join 到事件上（signal_date → syn_signal/us_signal/asia_signal）。"""
    daily = daily.copy()
    daily["date"] = pd.to_datetime(daily["date"]).dt.normalize()
    events = events.copy()
    events["date"] = pd.to_datetime(events["signal_date"]).dt.normalize()
    return events.merge(
        daily[["date", "us_signal", "asia_signal", "syn_signal"]], on="date", how="left"
    ).drop(columns=["date"])


def _block(exc: list[float]) -> dict:
    exc = [v for v in exc if not (isinstance(v, float) and np.isnan(v))]
    t, p = stats.t_test(exc)
    arr = np.asarray(exc, dtype=float) if exc else np.array([])
    return {
        "n": len(exc),
        "mean_excess": round(float(arr.mean()), 2) if len(arr) else None,
        "median_excess": round(float(np.median(arr)), 2) if len(arr) else None,
        "win_rate": round(float((arr > 0).mean()) * 100, 1) if len(arr) else None,
        "t": round(t, 2) if t is not None else None,
        "p": round(p, 4) if p is not None else None,
    }


def stratify_by_state(events: pd.DataFrame) -> dict:
    """按 source × syn_signal 分组统计各 horizon 超额。键 (source, state)。"""
    out: dict = {}
    for src in SOURCES:
        sub = events[events["source"] == src]
        for state in RISK_STATES:
            g = sub[sub["syn_signal"] == state]
            out[(src, state)] = {
                f"h{h}": _block(g[f"excess{h}"].tolist()) for h in HORIZONS
            }
    return out


def filter_simulation(events: pd.DataFrame) -> dict:
    """过滤模拟：全样本 vs 只保留 RISK_ON+NEUTRAL 日（T+20 为主）。"""
    out: dict = {}
    for src in SOURCES:
        sub = events[events["source"] == src]
        kept = sub[sub["syn_signal"].isin(KEEP_STATES)]
        row: dict = {"all_n": len(sub), "kept_n": len(kept)}
        for h in HORIZONS:
            all_exc = sub[f"excess{h}"].dropna().tolist()
            kept_exc = kept[f"excess{h}"].dropna().tolist()
            row[f"all_mean_excess{h}"] = round(float(np.mean(all_exc)), 2) if all_exc else None
            row[f"kept_mean_excess{h}"] = round(float(np.mean(kept_exc)), 2) if kept_exc else None
            t, p = stats.t_test(kept_exc)
            row[f"kept_t{h}"] = round(t, 2) if t is not None else None
            row[f"kept_p{h}"] = round(p, 4) if p is not None else None
        out[src] = row
    return out


def render_markdown(strat: dict, sim: dict, daily: pd.DataFrame, meta: dict) -> str:
    state_counts = daily["syn_signal"].value_counts().to_dict()
    lines = [
        "# A股信号源 外盘分层过滤验证",
        "",
        f"> 区间：{meta['start']} ~ {meta['end']}｜股票池：沪深300（{meta['n_stocks']} 只）｜去重后独立样本",
        "> 外盘状态对齐无前视：美股隔夜用交易日期 < 当日的最新收盘；亚太用同日收盘（均早于 15:10）。",
        "> 合成逻辑与实盘 ashare-global-signal 技能完全一致（global_math 同款函数）。",
        "",
        "## 回测窗口内各外盘状态的交易日分布",
        "",
        "| 状态 | 天数 |",
        "|---|---|",
    ]
    for state in RISK_STATES:
        lines.append(f"| {state} | {state_counts.get(state, 0)} |")
    lines += [
        "",
        "## 分层超额（T+20，去重后）",
        "",
        "| 信号源 | 外盘状态 | 样本数 | 平均超额% | 超额中位% | 超胜率% | t值 | p值 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for src in SOURCES:
        for state in RISK_STATES:
            b = strat[(src, state)]["h20"]
            fmt = lambda v: v if v is not None else "-"  # noqa: E731
            lines.append(
                f"| {SOURCE_NAME[src]} | {state} | {b['n']} | {fmt(b['mean_excess'])} "
                f"| {fmt(b['median_excess'])} | {fmt(b['win_rate'])} | {fmt(b['t'])} | {fmt(b['p'])} |"
            )
    lines += [
        "",
        "## 过滤模拟：只在 RISK_ON+NEUTRAL 日买入 vs 全样本",
        "",
        "| 信号源 | 持有期 | 全样本 n | 全样本平均超额% | 过滤后 n | 过滤后平均超额% | 过滤后 t值 | 过滤后 p值 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for src in SOURCES:
        s = sim[src]
        fmt = lambda v: v if v is not None else "-"  # noqa: E731
        for h in HORIZONS:
            lines.append(
                f"| {SOURCE_NAME[src]} | T+{h} | {s['all_n']} | {fmt(s[f'all_mean_excess{h}'])} "
                f"| {s['kept_n']} | {fmt(s[f'kept_mean_excess{h}'])} "
                f"| {fmt(s[f'kept_t{h}'])} | {fmt(s[f'kept_p{h}'])} |"
            )
    lines.append("")
    return "\n".join(lines) + "\n"


def _attach_returns(events: pd.DataFrame, bars_map: dict) -> pd.DataFrame:
    all_fwd = {code: stats.forward_returns_series(bars) for code, bars in bars_map.items()}
    bench = stats.compute_benchmark(all_fwd)
    evs = events.to_dict("records")
    evs = stats.attach_returns(evs, all_fwd, bench)
    return pd.DataFrame(evs)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="外盘分层过滤验证")
    parser.add_argument("--events", help="信号事件 CSV（默认取最新 signal_events_*.csv）")
    parser.add_argument("--daily", type=Path, default=DEFAULT_DAILY, help="global_replay 输出 CSV")
    parser.add_argument("--bars-dir", type=Path, default=BARS_DIR)
    parser.add_argument("--gap", type=int, default=10)
    parser.add_argument("--output-dir", default="reports")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    events_path = args.events
    if not events_path:
        candidates = sorted(glob.glob(str(DATA_DIR / "signal_events_*.csv")))
        if not candidates:
            print("错误: 找不到信号事件 CSV", file=sys.stderr)
            return 1
        events_path = candidates[-1]
    if not args.daily.exists():
        print(f"错误: 缺少 {args.daily}，请先运行 global_replay.py", file=sys.stderr)
        return 1

    df = pd.read_csv(events_path, dtype={"code": str})
    df = df.sort_values(["code", "source", "idx"]).reset_index(drop=True)
    daily = pd.read_csv(args.daily)

    bars_map = _load_bars(args.bars_dir)
    print(f"载入 {len(bars_map)} 只个股日线，{len(df)} 条事件")

    dedup = _dedup(df, gap=args.gap)
    print(f"去重（gap={args.gap}）后 {len(dedup)} 条")

    events = _attach_returns(dedup, bars_map)
    events = attach_signals(events, daily)
    unmatched = int(events["syn_signal"].isna().sum())
    if unmatched:
        print(f"警告: {unmatched} 条事件未匹配到外盘信号日期", file=sys.stderr)

    strat = stratify_by_state(events)
    sim = filter_simulation(events)

    daily_dates = pd.to_datetime(daily["date"])
    meta = {
        "start": str(daily_dates.min().date()),
        "end": str(daily_dates.max().date()),
        "n_stocks": len(bars_map),
    }
    md = render_markdown(strat, sim, daily, meta)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / f"ashare_global_stratify_{pd.Timestamp.now():%Y%m%d}.md"
    md_path.write_text(md, encoding="utf-8")
    print(f"报告: {md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
