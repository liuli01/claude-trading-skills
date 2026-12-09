"""恐慌日抄底快进快出（scalp）回测。

策略规格：
- 阶段性低点：收盘 ≤ 前 low_win 日最低收盘 ×(1+low_band)（30/60/120 日窗口）
- 触发：盘中最低价 ≤ 前收 ×(1+trigger_th/100)（默认 -3%，盘中触价）
- 量能对照：放量（量比≥1.2）/ 全部 / 缩量（量比<0.8）
- 入场：触发价 = 前收×(1+trigger_th/100)（盘中限价买单口径）
- 出场：T+1/T+2 盘中涨 target_pct（默认 +3%）卖出；高开过目标按开盘价；
  到期未触发按 T+2 收盘退出（TIME）；可选止损 stop_pct（None=无止损，用户原规格）
- T+1 规则：买入当日不可卖出，出场检查从 T+1 开始
- 单笔持仓：持仓期内新信号跳过

用法：
    python3 scripts/ashare/backtest/scalp_sim.py \
        --data-dir data/ashare/index_bars_full --output-dir reports/

输出：reports/ashare_bounce_scalp_YYYYMMDD.md + 成交明细 CSV。
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from itertools import product
from pathlib import Path

import pandas as pd

_REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from capitulation_sim import equity_curve, summarize  # noqa: E402

LOW_BAND = 0.03
TRIGGER_TH = -3.0
TARGET_PCT = 3.0
SELL_DAYS = 2
COST_PCT = 0.05
VOL_WIN = 20

GRID_LOW_WIN = [30, 60, 120]
GRID_STOP: list[float | None] = [None, 4.0]
GRID_TRIGGER = [-1.0, -2.0, -3.0]  # 盘中触发跌幅（按指数波动率可调）
GRID_TARGET = [1.0, 2.0, 3.0]  # T+1/T+2 止盈目标

INDICES = [("sh000001", "上证指数"), ("sz399006", "创业板指"), ("sh000688", "科创50")]


def find_intraday_signals(
    df: pd.DataFrame,
    low_win: int = 120,
    low_band: float = LOW_BAND,
    trigger_th: float = TRIGGER_TH,
    vol_th: float | None = None,
    vol_below: float | None = None,
    vol_win: int = VOL_WIN,
) -> pd.Series:
    """阶段性低点（收盘口径，无前视）+ 盘中触价大跌 的信号序列。"""
    close = df["close"].astype(float)
    low = df["low"].astype(float)
    amount = df["amount"].astype(float)
    prev_close = close.shift(1)
    low_ref = prev_close.rolling(low_win).min()
    cond = (close <= low_ref * (1 + low_band)) & (low <= prev_close * (1 + trigger_th / 100))
    vr = amount / amount.shift(1).rolling(vol_win).mean()
    if vol_th is not None:
        cond &= vr >= vol_th
    if vol_below is not None:
        cond &= vr < vol_below
    return cond.fillna(False)


def simulate_scalp(
    df: pd.DataFrame,
    sig: pd.Series,
    trigger_th: float = TRIGGER_TH,
    target_pct: float = TARGET_PCT,
    stop_pct: float | None = None,
    sell_days: int = SELL_DAYS,
    cost_pct: float = COST_PCT,
) -> list[dict]:
    """盘中触价入场、T+1/T+2 止盈或到期退出的快进快出模拟。"""
    n = len(df)
    opens = df["open"].to_numpy(dtype=float)
    highs = df["high"].to_numpy(dtype=float)
    lows = df["low"].to_numpy(dtype=float)
    closes = df["close"].to_numpy(dtype=float)
    dates = df["date"].tolist()
    sig_idx = list(sig[sig].index)
    trades: list[dict] = []
    next_free = 0
    for i in sig_idx:
        if i < next_free or i == 0:
            continue
        entry = round(float(closes[i - 1]) * (1 + trigger_th / 100), 2)
        target = round(entry * (1 + target_pct / 100), 2)
        stop = round(entry * (1 - stop_pct / 100), 2) if stop_pct is not None else None
        last_allowed = min(i + sell_days, n - 1)
        exit_idx, exit_price, reason = last_allowed, float(closes[last_allowed]), "TIME"
        for j in range(i + 1, last_allowed + 1):  # T+1 规则：入场日不检查出场
            o, h, l, c = opens[j], highs[j], lows[j], closes[j]
            if stop is not None and o <= stop:
                exit_idx, exit_price, reason = j, float(o), "STOP"
                break
            if o >= target:
                exit_idx, exit_price, reason = j, float(o), "TARGET"
                break
            if stop is not None and l <= stop:
                exit_idx, exit_price, reason = j, stop, "STOP"
                break
            if h >= target:
                exit_idx, exit_price, reason = j, target, "TARGET"
                break
        if last_allowed == n - 1 and reason == "TIME" and sell_days > (last_allowed - i):
            reason = "DATA_END"
        ret_pct = (exit_price / entry - 1) * 100 - cost_pct
        trades.append(
            {
                "signal_date": str(pd.Timestamp(dates[i]).date()),
                "entry_date": str(pd.Timestamp(dates[i]).date()),
                "entry_price": entry,
                "exit_date": str(pd.Timestamp(dates[exit_idx]).date()),
                "exit_price": round(exit_price, 2),
                "exit_reason": reason,
                "hold_days": exit_idx - i,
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


def render_markdown(results: dict, date_str: str) -> str:
    lines = [
        f"# 恐慌日抄底快进快出回测（{date_str}）",
        "",
        "> 策略：阶段性低点（收盘 ≤ 前 N 日最低收盘 ×1.03）+ 盘中跌 ≤trigger 触价买入"
        "（入场价=前收×(1+trigger)），T+1/T+2 盘中涨 target 卖出，到期按 T+2 收盘退出。"
        "T+1 规则：买入当日不可卖。成本往返 0.05%。",
        "",
        "## 全局领先（n≥10，按 t 值排序前 15）",
        "",
        "| 指数 | 低点窗口 | 触发% | 目标% | 量能组 | 止损 | 次数 | 胜率 | 均值 | t 值 | 最差 |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    rows = []
    for idx_name, combos in results.items():
        for c in combos:
            rows.append((idx_name, c))
    big = [r for r in rows if (r[1]["summary"]["n"] or 0) >= 10]
    big.sort(key=lambda x: (x[1]["summary"]["t_stat"] or 0), reverse=True)
    for idx_name, c in big[:15]:
        s = c["summary"]
        lines.append(
            f"| {idx_name} | {c['low_win']}日 | {c['trigger']} | {c['target']} | {c['vol_group']} | "
            f"{_fmt_stop(c['stop'])} | {s['n']} | {_fmt_wr(s['win_rate'])} | "
            f"{_fmt_pct(s['avg_pct'])} | {_fmt_t(s['t_stat'])} | {_fmt_pct(s['worst_pct'])} |"
        )
    lines += [
        "",
        "## 对照基准（120 日窗口 + 放量组 + 无止损：触发 × 目标）",
        "",
        "| 指数 | 触发% | 目标% | 次数 | 胜率 | 均值 | t 值 |",
        "|---|---|---|---|---|---|---|",
    ]
    for idx_name, combos in results.items():
        ref = [
            c
            for c in combos
            if c["low_win"] == 120 and c["vol_group"] == "放量≥1.2" and c["stop"] is None
        ]
        for c in ref:
            s = c["summary"]
            lines.append(
                f"| {idx_name} | {c['trigger']} | {c['target']} | {s['n']} | "
                f"{_fmt_wr(s['win_rate'])} | {_fmt_pct(s['avg_pct'])} | {_fmt_t(s['t_stat'])} |"
            )
    lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="恐慌日抄底快进快出回测")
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
    results: dict = {}
    all_rows: list[dict] = []

    for code, name in INDICES:
        path = data_dir / f"{code}.csv"
        if not path.exists():
            print(f"警告: 缺 {path}，跳过 {name}", file=sys.stderr)
            continue
        df = pd.read_csv(path, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
        combos = []
        for low_win, trigger, target, stop in product(
            GRID_LOW_WIN, GRID_TRIGGER, GRID_TARGET, GRID_STOP
        ):
            for gname, kw in [
                ("放量≥1.2", {"vol_th": 1.2}),
                ("全部", {}),
                ("缩量<0.8", {"vol_below": 0.8}),
            ]:
                sig = find_intraday_signals(df, low_win=low_win, trigger_th=trigger, **kw)
                trades = simulate_scalp(df, sig, trigger_th=trigger, target_pct=target, stop_pct=stop)
                s = summarize(trades)
                combos.append(
                    {
                        "low_win": low_win,
                        "trigger": trigger,
                        "target": target,
                        "vol_group": gname,
                        "stop": stop,
                        "summary": s,
                    }
                )
                for t in trades:
                    all_rows.append(
                        {
                            "index": name,
                            "low_win": low_win,
                            "trigger": trigger,
                            "target": target,
                            "vol_group": gname,
                            "stop": _fmt_stop(stop),
                            **t,
                        }
                    )
        results[name] = combos

    date_str = datetime.now().strftime("%Y%m%d")
    md = render_markdown(results, date_str)
    (out_dir / f"ashare_bounce_scalp_{date_str}.md").write_text(md, encoding="utf-8")
    if all_rows:
        pd.DataFrame(all_rows).to_csv(
            out_dir / f"ashare_bounce_scalp_trades_{date_str}.csv",
            index=False,
            encoding="utf-8-sig",
        )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_bounce_scalp_{date_str}.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
