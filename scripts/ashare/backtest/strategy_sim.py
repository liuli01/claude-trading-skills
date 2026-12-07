"""整条链路策略回测：突破计划原生出场 + 闸门限仓。

对去重后的 VCP 信号，按实盘 plan_breakouts 口径模拟每笔交易：
- 入场：信号次日开盘价（T+1 可成交的悲观假设）；入场日一字涨停则跳过（买不进）
- 止损：pivot − final_depth_pct×1.2（夹 3%–10%），与 breakout_plan.stop_pct 一致
- 止盈：2R / 3R（R = 入场价 − 止损价）
- 兜底：T+20 收盘强制离场
- 同根K线同时穿越止损与止盈 → 保守口径止损优先；跳空穿越按开盘价成交
- 闸门：SEVERE（cap=0）日信号不进场

用法：
    python3 scripts/ashare/backtest/strategy_sim.py --output-dir reports/
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "skills" / "ashare-breakout-planner" / "scripts"))
import breakout_plan as bp  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
BARS_DIR = REPO_ROOT / "data" / "ashare" / "backtest" / "hs300" / "bars"
DEFAULT_EVENTS = REPO_ROOT / "data" / "ashare" / "backtest" / "signal_events_20261204.csv"
DEFAULT_GATE = REPO_ROOT / "data" / "ashare" / "backtest" / "gate_daily.csv"
MAX_HOLD = 20  # T+20 兜底


def _limit_pct(code: str) -> float:
    return 0.20 if str(code).startswith(("300", "301", "688")) else 0.10


def _is_one_word_limit_up(code: str, prev_close: float, o: float, h: float, l: float, c: float) -> bool:
    if o == h == l == c:
        limit = _limit_pct(code)
        return prev_close > 0 and o / prev_close - 1 >= limit - 0.005
    return False


def walk_exits(
    opens: np.ndarray,
    highs: np.ndarray,
    lows: np.ndarray,
    closes: np.ndarray,
    entry_idx: int,
    stop: float,
    target_2r: float,
    target_3r: float,
) -> tuple[int, str, float]:
    """从入场次日起逐日推进出场，返回 (exit_idx, exit_reason, exit_price)。

    规则：止损优先（含跳空低开按开盘价成交）→ 3R → 2R → T+20 收盘兜底；
    数据不足 20 根时按最后一根收盘离场。供 strategy_sim 与修复变体共用。
    """
    n = len(opens)
    for j in range(entry_idx + 1, min(entry_idx + 1 + MAX_HOLD, n)):
        hold_days = j - entry_idx
        o, h, l, c = opens[j], highs[j], lows[j], closes[j]
        # 保守口径：先查止损（含跳空低开跌破）
        if o <= stop or l <= stop:
            return j, "stop", (o if o <= stop else stop)
        if h >= target_3r:
            return j, "3R", target_3r
        if h >= target_2r:
            return j, "2R", target_2r
        if hold_days >= MAX_HOLD:
            return j, "T+20", c
    # 数据不足 20 根：按最后一根收盘离场
    last = min(entry_idx + MAX_HOLD, n - 1)
    return last, "T+20", closes[last]


def simulate_trade(
    code: str,
    sig_idx: int,
    bars: pd.DataFrame,
    pivot: float,
    final_depth_pct: float | None,
) -> dict | None:
    """模拟单笔交易，返回 {exit_reason, r_multiple, hold_days, ...} 或 None（跳过）。

    sig_idx: 信号日在 bars 中的位置；入场为 sig_idx+1 的开盘。
    """
    n = len(bars)
    entry_idx = sig_idx + 1
    if entry_idx >= n:
        return None
    opens = bars["open"].to_numpy(dtype=float)
    highs = bars["high"].to_numpy(dtype=float)
    lows = bars["low"].to_numpy(dtype=float)
    closes = bars["close"].to_numpy(dtype=float)
    prev_close = closes[sig_idx]
    entry = opens[entry_idx]
    if entry <= 0:
        return None
    # 入场日一字涨停 → 买不进，跳过
    if _is_one_word_limit_up(
        code, prev_close, opens[entry_idx], highs[entry_idx], lows[entry_idx], closes[entry_idx]
    ):
        return None

    sp = bp.stop_pct(final_depth_pct if final_depth_pct else 5.0)
    stop = round(pivot * (1 - sp / 100), 2)
    risk = entry - stop
    if risk <= 0:
        return None
    target_2r = entry + 2 * risk
    target_3r = entry + 3 * risk

    exit_idx, exit_reason, exit_price = walk_exits(
        opens, highs, lows, closes, entry_idx, stop, target_2r, target_3r
    )

    r = (exit_price / entry - 1) * 100 - 0.10  # friction 0.10%
    return {
        "code": code,
        "entry_date": str(pd.Timestamp(bars["date"].iloc[entry_idx]).date()),
        "exit_date": str(pd.Timestamp(bars["date"].iloc[exit_idx]).date()),
        "entry": round(entry, 2),
        "stop": stop,
        "exit": round(exit_price, 2),
        "exit_reason": exit_reason,
        "hold_days": exit_idx - entry_idx,
        "pct_return": round(r, 2),
        "r_multiple": round(r / (risk / entry * 100), 2),
    }


def dedup_events(events: pd.DataFrame, gap: int = 10) -> pd.DataFrame:
    """去重：同 code 在 gap 个交易日内连续命中视为同簇，只留首次。

    必须按 code 分组（groupby），跨股票共用 last 会污染各自的 idx 比较。
    """
    keep: list[int] = []
    for _, grp in events.groupby("code", sort=False):
        last = None
        for i, row in grp.iterrows():
            if last is None or row["idx"] - last > gap:
                keep.append(i)
                last = row["idx"]
    return events.loc[keep]


def run_strategy(
    events: pd.DataFrame,
    bars_map: dict[str, pd.DataFrame],
    gate_daily: pd.DataFrame,
) -> list[dict]:
    """对去重后 VCP 事件逐笔模拟，返回交易结果列表。

    events 需含 code/signal_date/idx/pivot/final_depth_pct。
    gate_daily 需含 date/level/cap，SEVERE 日（cap=0）不进场。
    """
    gate = gate_daily.copy()
    gate["date"] = pd.to_datetime(gate["date"]).dt.normalize()
    gate_map = dict(zip(gate["date"], gate["cap"]))
    trades: list[dict] = []
    skipped_limit = 0
    skipped_gate = 0
    for _, e in events.iterrows():
        bars = bars_map.get(e["code"])
        if bars is None:
            continue
        sig_date = pd.Timestamp(e["signal_date"]).normalize()
        cap = gate_map.get(sig_date, 100)
        if cap <= 0:
            skipped_gate += 1
            continue
        res = simulate_trade(
            str(e["code"]), int(e["idx"]), bars,
            float(e["pivot"]), e["final_depth_pct"],
        )
        if res is None:
            skipped_limit += 1
            continue
        res["signal_date"] = str(sig_date.date())
        res["gate_cap"] = cap
        trades.append(res)
    print(f"闸门 SEVERE 过滤 {skipped_gate} 笔；一字涨停不可买 {skipped_limit} 笔；成交 {len(trades)} 笔")
    return trades


def summarize(trades: list[dict]) -> dict:
    """汇总：胜率、盈亏比、期望 R、平均持有、按出场原因分布。"""
    if not trades:
        return {"n": 0}
    r = np.array([t["r_multiple"] for t in trades], dtype=float)
    wins = r[r > 0]
    losses = r[r < 0]
    reasons = {}
    for t in trades:
        reasons[t["exit_reason"]] = reasons.get(t["exit_reason"], 0) + 1
    return {
        "n": len(trades),
        "win_rate": round(float((r > 0).mean()) * 100, 1),
        "avg_r": round(float(r.mean()), 3),
        "median_r": round(float(np.median(r)), 3),
        "total_r": round(float(r.sum()), 2),
        "avg_win": round(float(wins.mean()), 2) if len(wins) else None,
        "avg_loss": round(float(losses.mean()), 2) if len(losses) else None,
        "profit_factor": round(float(wins.sum() / abs(losses.sum())), 2) if len(losses) and losses.sum() != 0 else None,
        "avg_hold": round(float(np.mean([t["hold_days"] for t in trades])), 1),
        "t_stat": round(float(r.mean() / (r.std(ddof=1) / np.sqrt(len(r)))), 2) if len(r) > 1 else None,
        "exit_reasons": reasons,
    }


def equity_curve(trades: list[dict], start: float = 100000.0) -> pd.Series:
    """按成交顺序复利累积资金曲线。"""
    eq = [start]
    for t in trades:
        eq.append(eq[-1] * (1 + t["r_multiple"] * 0.01))  # 每笔按 1R=1% 风险口径
    return pd.Series(eq)


def render_markdown(summary: dict, trades: list[dict], curve: pd.Series) -> str:
    lines = [
        "# A股链路策略回测（突破计划原生出场）",
        "",
        f"> VCP 主信号；入场次日开盘；止损=pivot−末次收缩深度×1.2(夹3–10%)；止盈 2R/3R；T+20 兜底；"
        f"跳空穿越止损优先；一字涨停跳过；friction 0.10%。",
        "",
        "## 汇总",
        "",
        "| 指标 | 值 |",
        "|---|---|",
    ]
    if summary.get("n"):
        rows = [
            ("交易笔数", summary["n"]),
            ("胜率", f"{summary['win_rate']}%"),
            ("平均 R", summary["avg_r"]),
            ("中位 R", summary["median_r"]),
            ("累计 R", summary["total_r"]),
            ("平均盈利 R", summary["avg_win"]),
            ("平均亏损 R", summary["avg_loss"]),
            ("盈亏比", summary["profit_factor"]),
            ("平均持有（交易日）", summary["avg_hold"]),
        ]
        for k, v in rows:
            lines.append(f"| {k} | {v} |")
        lines += ["", "## 出场原因分布", "", "| 原因 | 笔数 |", "|---|---|"]
        for reason, cnt in sorted(summary["exit_reasons"].items(), key=lambda x: -x[1]):
            lines.append(f"| {reason} | {cnt} |")
        # 资金曲线摘要
        lines += [
            "",
            "## 资金曲线（1R=1% 风险口径，逐笔复利）",
            "",
            f"起点 100000 → 终点 {curve.iloc[-1]:,.0f}（{((curve.iloc[-1]/100000)-1)*100:+.1f}%）",
            f"最大回撤 {_max_drawdown(curve):.1f}%",
        ]
    else:
        lines.append("| 无成交 | - |")
    lines.append("")
    return "\n".join(lines) + "\n"


def _max_drawdown(curve: pd.Series) -> float:
    peak = curve.cummax()
    dd = (curve - peak) / peak
    return float(dd.min() * 100)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="整条链路策略回测")
    parser.add_argument("--events", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--gate", type=Path, default=DEFAULT_GATE)
    parser.add_argument("--bars-dir", type=Path, default=BARS_DIR)
    parser.add_argument("--gap", type=int, default=10)
    parser.add_argument("--output-dir", default="reports")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    if not args.events.exists():
        print(f"错误: 缺少事件 {args.events}", file=sys.stderr)
        return 1
    if not args.gate.exists():
        print(f"错误: 缺少闸门回放 {args.gate}，先运行 gate_replay.py", file=sys.stderr)
        return 1

    events = pd.read_csv(args.events, dtype={"code": str})
    if "pivot" not in events.columns:
        print("错误: 事件缺少 pivot/final_depth_pct 字段，请用新版 replay.py 重新生成", file=sys.stderr)
        return 1
    events = events[events["source"] == "vcp"].sort_values(["code", "idx"]).reset_index(drop=True)
    events = dedup_events(events, gap=args.gap)

    bars_map: dict = {}
    for p in args.bars_dir.glob("*.csv"):
        df = pd.read_csv(p)
        df["date"] = pd.to_datetime(df["date"])
        bars_map[p.stem] = df.sort_values("date").reset_index(drop=True)
    gate = pd.read_csv(args.gate)

    print(f"VCP 去重后 {len(events)} 个信号")
    trades = run_strategy(events, bars_map, gate)
    summary = summarize(trades)
    curve = equity_curve(trades)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(summary, trades, curve)
    md_path = out_dir / f"ashare_strategy_{pd.Timestamp.now():%Y%m%d}.md"
    md_path.write_text(md, encoding="utf-8")
    print(f"报告: {md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
