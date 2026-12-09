"""低开低吸（gap-buy）收官回测：固定规格、样本内外分段。

规格（探索期已收敛，固定不再调参）：
- 信号：当日开盘价 ≤ 前收×(1+gap_th)（低开阈值 -1%）
- 入场：当日开盘价买入（低开即买）
- 出场：T+1（次日）盘中涨 target_pct（默认 +1%）止盈（高开过目标按开盘价），
  未触发按 T+1 收盘退出（TIME）
- T+1 规则：买入当日不可卖；可选止损 T+1 起检查（止损优先）
- 验证：训练段 ≤2018 / 测试段 ≥2019 分段 + 全样本 20% 仓位复利净值

用法：
    python3 scripts/ashare/backtest/gap_buy_sim.py \
        --data-dir data/ashare/index_bars_full --output-dir reports/
输出：reports/ashare_gap_buy_YYYYMMDD.md + 成交明细 CSV。
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

_REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from capitulation_sim import equity_curve, summarize  # noqa: E402

GAP_TH = -1.0
TARGET_PCT = 1.0
COST_PCT = 0.05
TRAIN_END = "2018-12-31"

# 收官规格（探索期收敛结果，固定不再调参）
SPECS = [
    ("sh000016", "上证50", None),   # 全量（探索期最佳组合，t=2.25）
    ("sh000016", "上证50", 1.2),    # 放量组对照
    ("sh000688", "科创50", None),  # 方向性偏正（t=1.42）
    ("sz399006", "创业板指", None), # 方向性偏正（t=1.05）
]
GRID_STOP: list[float | None] = [None, 3.0]
GRID_GAP = [-1.0, -2.0]


def find_signals(
    df: pd.DataFrame,
    gap_th: float = GAP_TH,
    vol_th: float | None = None,
    vol_win: int = 20,
) -> pd.Series:
    """低开信号：开盘 ≤ 前收×(1+gap_th)（无前视）。"""
    close = df["close"].astype(float)
    open_ = df["open"].astype(float)
    amount = df["amount"].astype(float)
    cond = open_ <= close.shift(1) * (1 + gap_th / 100)
    if vol_th is not None:
        vr = amount / amount.shift(1).rolling(vol_win).mean()
        cond &= vr >= vol_th
    return cond.fillna(False)


def simulate(
    df: pd.DataFrame,
    sig: pd.Series,
    target_pct: float = TARGET_PCT,
    stop_pct: float | None = None,
    cost_pct: float = COST_PCT,
) -> list[dict]:
    """低开买入、T+1 止盈或收盘退出的模拟。"""
    n = len(df)
    opens = df["open"].to_numpy(dtype=float)
    highs = df["high"].to_numpy(dtype=float)
    lows = df["low"].to_numpy(dtype=float)
    closes = df["close"].to_numpy(dtype=float)
    dates = df["date"].tolist()
    sig_idx = list(sig[sig].index)
    trades: list[dict] = []
    next_free = 0
    for t in sig_idx:
        if t < next_free or t + 1 >= n:
            continue
        entry = round(float(opens[t]), 2)
        tp = round(entry * (1 + target_pct / 100), 2)
        stop = round(entry * (1 - stop_pct / 100), 2) if stop_pct is not None else None
        exit_idx = t + 1  # T+1 出场
        o, h, l, c = opens[exit_idx], highs[exit_idx], lows[exit_idx], closes[exit_idx]
        exit_price, reason = float(c), "TIME"
        if stop is not None and o <= stop:
            exit_price, reason = float(o), "STOP"
        elif o >= tp:
            exit_price, reason = float(o), "TARGET"
        elif stop is not None and l <= stop:
            exit_price, reason = stop, "STOP"
        elif h >= tp:
            exit_price, reason = tp, "TARGET"
        if exit_idx == n - 1 and reason == "TIME":
            reason = "DATA_END"
        ret_pct = (exit_price / entry - 1) * 100 - cost_pct
        trades.append(
            {
                "signal_date": str(pd.Timestamp(dates[t]).date()),
                "entry_date": str(pd.Timestamp(dates[t]).date()),
                "entry_price": entry,
                "exit_date": str(pd.Timestamp(dates[exit_idx]).date()),
                "exit_price": round(exit_price, 2),
                "exit_reason": reason,
                "hold_days": exit_idx - t,
                "ret_pct": round(ret_pct, 3),
            }
        )
        next_free = exit_idx + 1
    return trades


def _fmt_pct(x: float | None, digits: int = 2) -> str:
    return "—" if x is None else f"{x:+.{digits}f}%"


def _fmt_wr(x: float | None) -> str:
    return "—" if x is None else f"{x * 100:.0f}%"


def _fmt_t(x: float | None) -> str:
    return "—" if x is None else f"{x:.2f}"


def _fmt_stop(stop: float | None) -> str:
    return "无止损" if stop is None else f"{stop:.0f}%"


def _seg(trades: list[dict], end: str, before: bool) -> list[dict]:
    return [t for t in trades if (t["signal_date"] <= end) == before]


def _safe(s: dict, key: str) -> float | None:
    return s.get(key)


def render_markdown(results: list[dict], date_str: str) -> str:
    lines = [
        f"# 低开低吸收官回测（{date_str}）",
        "",
        "> 固定规格：指数低开≤阈值 → 开盘价买入 → T+1 盘中涨目标%止盈"
        "（高开按开盘价），未触发按 T+1 收盘退出。T+1 规则买入当日不可卖。"
        "训练段 ≤2018 / 测试段 ≥2019。",
        "",
        "| 指数 | 低开阈值 | 量能 | 止损 | 段 | 次数 | 胜率 | 均值 | t 值 | 最差 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        for seg_name, s in (("训练≤2018", r["train"]), ("测试≥2019", r["test"]), ("全样本", r["full"])):
            lines.append(
                f"| {r['index']} | {r['gap']}% | {r['vol']} | {_fmt_stop(r['stop'])} | "
                f"{seg_name} | {s['n']} | {_fmt_wr(s['win_rate'])} | "
                f"{_fmt_pct(_safe(s, 'avg_pct'))} | {_fmt_t(_safe(s, 't_stat'))} | {_fmt_pct(_safe(s, 'worst_pct'))} |"
            )
    lines += [
        "",
        "## 全样本净值（20% 仓位复利）",
        "",
        "| 指数 | 低开阈值 | 量能 | 止损 | 总收益 | 最大回撤 |",
        "|---|---|---|---|---|---|",
    ]
    for r in results:
        eq = r["equity"]
        lines.append(
            f"| {r['index']} | {r['gap']}% | {r['vol']} | {_fmt_stop(r['stop'])} | "
            f"{_fmt_pct(eq['total_return_pct'])} | {eq['max_drawdown_pct']:.1f}% |"
        )
    lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="低开低吸收官回测")
    parser.add_argument("--data-dir", default=str(_REPO_ROOT / "data" / "ashare" / "index_bars_full"))
    parser.add_argument("--output-dir", default=str(_REPO_ROOT / "reports"))
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    data_dir = Path(args.data_dir)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    results: list[dict] = []
    all_rows: list[dict] = []

    for code, name, vol_th in SPECS:
        path = data_dir / f"{code}.csv"
        if not path.exists():
            print(f"警告: 缺 {path}，跳过 {name}", file=sys.stderr)
            continue
        df = pd.read_csv(path, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
        for gap in GRID_GAP:
            sig = find_signals(df, gap_th=gap, vol_th=vol_th)
            for stop in GRID_STOP:
                trades = simulate(df, sig, stop_pct=stop)
                results.append(
                    {
                        "index": name,
                        "gap": gap,
                        "vol": f"≥{vol_th}" if vol_th else "全部",
                        "stop": stop,
                        "train": summarize(_seg(trades, TRAIN_END, True)),
                        "test": summarize(_seg(trades, TRAIN_END, False)),
                        "full": summarize(trades),
                        "equity": equity_curve(trades),
                    }
                )
                for t in trades:
                    all_rows.append(
                        {
                            "index": name,
                            "gap": gap,
                            "vol": f"≥{vol_th}" if vol_th else "全部",
                            "stop": _fmt_stop(stop),
                            **t,
                        }
                    )

    date_str = datetime.now().strftime("%Y%m%d")
    md = render_markdown(results, date_str)
    (out_dir / f"ashare_gap_buy_{date_str}.md").write_text(md, encoding="utf-8")
    if all_rows:
        pd.DataFrame(all_rows).to_csv(
            out_dir / f"ashare_gap_buy_trades_{date_str}.csv", index=False, encoding="utf-8-sig"
        )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_gap_buy_{date_str}.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
