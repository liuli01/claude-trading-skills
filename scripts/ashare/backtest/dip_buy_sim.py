"""大跌次日低开买入（dip-buy）收官回测：固定规格、样本内外分段。

规格（探索期网格已收敛，本脚本只做固定验证，不再切参数）：
- 信号日 T：盘中 low 或收盘 ≤ 前收×(1+drop_th)（-3%）
- 低点过滤：T 日收盘 ≤ 前 low_win 日最低收盘 ×(1+low_band)（±3%）
- 量能过滤可选（vol_th=None 不过滤）
- 入场：T+1 低开（open < T 日收盘）→ T+1 开盘价买入，否则作废
- 出场：T+2 起（T+1 规则买入当日不可卖）盘中 +3% 止盈（高开按开盘价），
  window=5 日未触发按收盘退出；可选止损（T+2 起检查，止损优先）
- 验证：训练段 ≤2018 / 测试段 ≥2019 分段 + 全样本 20% 仓位复利净值

用法：
    python3 scripts/ashare/backtest/dip_buy_sim.py \
        --data-dir data/ashare/index_bars_full --output-dir reports/
输出：reports/ashare_dip_buy_YYYYMMDD.md + 成交明细 CSV。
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

DROP_TH = -3.0
LOW_BAND = 0.03
TARGET_PCT = 3.0
WINDOW = 5
COST_PCT = 0.05
TRAIN_END = "2018-12-31"

# 收官规格：index / low_win / vol_th（探索期收敛结果，固定不再调参）
SPECS = [
    ("sh000001", "上证指数", 30, None),
    ("sh000001", "上证指数", 30, 1.2),
    ("sh000016", "上证50", 30, None),
    ("sh000016", "上证50", 30, 1.2),
    ("sz399006", "创业板指", 10, None),
]
GRID_STOP: list[float | None] = [None, 5.0]


def find_signals(
    df: pd.DataFrame,
    low_win: int = 30,
    low_band: float = LOW_BAND,
    drop_th: float = DROP_TH,
    vol_th: float | None = None,
    vol_win: int = 20,
) -> pd.Series:
    """信号日 T：盘中或收盘大跌 ≥|drop_th| + 低点带（±low_band，无前视）。"""
    close = df["close"].astype(float)
    low = df["low"].astype(float)
    amount = df["amount"].astype(float)
    prev_close = close.shift(1)
    drop = pd.concat([low / prev_close - 1, close / prev_close - 1], axis=1).min(axis=1) * 100
    low_ref = prev_close.rolling(low_win).min()
    cond = (drop <= drop_th) & (close <= low_ref * (1 + low_band))
    if vol_th is not None:
        vr = amount / amount.shift(1).rolling(vol_win).mean()
        cond &= vr >= vol_th
    return cond.fillna(False)


def simulate(
    df: pd.DataFrame,
    sig: pd.Series,
    target_pct: float = TARGET_PCT,
    window: int = WINDOW,
    stop_pct: float | None = None,
    cost_pct: float = COST_PCT,
) -> list[dict]:
    """T+1 低开买入、T+2 起 +3% 止盈或到期退出的模拟。"""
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
        if opens[t + 1] >= closes[t]:  # T+1 未低开 → 信号作废
            continue
        entry_idx = t + 1
        entry = round(float(opens[entry_idx]), 2)
        tp = round(entry * (1 + target_pct / 100), 2)
        stop = round(entry * (1 - stop_pct / 100), 2) if stop_pct is not None else None
        last_allowed = min(entry_idx + window, n - 1)
        exit_idx, exit_price, reason = last_allowed, float(closes[last_allowed]), "TIME"
        for j in range(t + 2, last_allowed + 1):  # T+1 规则：买入日（t+1）不可卖
            o, h, l, c = opens[j], highs[j], lows[j], closes[j]
            if stop is not None and o <= stop:
                exit_idx, exit_price, reason = j, float(o), "STOP"
                break
            if o >= tp:
                exit_idx, exit_price, reason = j, float(o), "TARGET"
                break
            if stop is not None and l <= stop:
                exit_idx, exit_price, reason = j, stop, "STOP"
                break
            if h >= tp:
                exit_idx, exit_price, reason = j, tp, "TARGET"
                break
        if last_allowed == n - 1 and reason == "TIME" and window > (last_allowed - entry_idx):
            reason = "DATA_END"
        ret_pct = (exit_price / entry - 1) * 100 - cost_pct
        trades.append(
            {
                "signal_date": str(pd.Timestamp(dates[t]).date()),
                "entry_date": str(pd.Timestamp(dates[entry_idx]).date()),
                "entry_price": entry,
                "exit_date": str(pd.Timestamp(dates[exit_idx]).date()),
                "exit_price": round(exit_price, 2),
                "exit_reason": reason,
                "hold_days": exit_idx - entry_idx,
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


def render_markdown(results: list[dict], date_str: str) -> str:
    lines = [
        f"# 大跌次日低开买入收官回测（{date_str}）",
        "",
        "> 固定规格：信号日 T（盘中或收盘跌≥3%）+ 低点带（±3%）→ T+1 低开买入 → "
        "T+2 起 +3% 止盈（5 日窗口），T+1 规则买入当日不可卖。训练段 ≤2018 / 测试段 ≥2019。",
        "",
        "| 指数 | 低窗 | 量能 | 止损 | 段 | 次数 | 胜率 | 均值 | t 值 | 最差 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        for seg_name, s in (("训练≤2018", r["train"]), ("测试≥2019", r["test"]), ("全样本", r["full"])):
            lines.append(
                f"| {r['index']} | {r['low_win']}日 | {r['vol']} | {_fmt_stop(r['stop'])} | "
                f"{seg_name} | {s['n']} | {_fmt_wr(s['win_rate'])} | "
                f"{_fmt_pct(s['avg_pct'])} | {_fmt_t(s['t_stat'])} | {_fmt_pct(s['worst_pct'])} |"
            )
    lines += [
        "",
        "## 全样本净值（20% 仓位复利）",
        "",
        "| 指数 | 量能 | 止损 | 总收益 | 最大回撤 |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        eq = r["equity"]
        lines.append(
            f"| {r['index']} | {r['vol']} | {_fmt_stop(r['stop'])} | "
            f"{_fmt_pct(eq['total_return_pct'])} | {eq['max_drawdown_pct']:.1f}% |"
        )
    lines.append("")
    return "\n".join(lines) + "\n"


def _seg(trades: list[dict], end: str, before: bool) -> list[dict]:
    out = []
    for t in trades:
        if (t["signal_date"] <= end) == before:
            out.append(t)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="大跌次日低开买入收官回测")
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

    for code, name, low_win, vol_th in SPECS:
        path = data_dir / f"{code}.csv"
        if not path.exists():
            print(f"警告: 缺 {path}，跳过 {name}", file=sys.stderr)
            continue
        df = pd.read_csv(path, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
        sig = find_signals(df, low_win=low_win, vol_th=vol_th)
        for stop in GRID_STOP:
            trades = simulate(df, sig, stop_pct=stop)
            results.append(
                {
                    "index": name,
                    "low_win": low_win,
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
                        "low_win": low_win,
                        "vol": f"≥{vol_th}" if vol_th else "全部",
                        "stop": _fmt_stop(stop),
                        **t,
                    }
                )

    date_str = datetime.now().strftime("%Y%m%d")
    md = render_markdown(results, date_str)
    (out_dir / f"ashare_dip_buy_{date_str}.md").write_text(md, encoding="utf-8")
    if all_rows:
        pd.DataFrame(all_rows).to_csv(
            out_dir / f"ashare_dip_buy_trades_{date_str}.csv", index=False, encoding="utf-8-sig"
        )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_dip_buy_{date_str}.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
