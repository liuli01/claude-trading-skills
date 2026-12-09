"""指数恐慌出清反弹（capitulation bounce）信号回测。

信号定义（无前视，全部用昨日及以前数据）：
- 低位：收盘 ≤ 前 low_win 日最低收盘 × (1 + low_band)（阶段性低位）
- 大跌：单日跌幅 ≤ drop_th（默认 -2.0%）
- 放量：当日成交额 / 前 vol_win 日成交额均值 ≥ vol_th（默认 1.2，恐慌出清）
  缩量组（vol_th<0.8）在五个指数历史上被证伪，仅作对照组保留。

交易规则：
- 信号日次日开盘价入场（T+1 open），同一时间只持有一笔
- 止损 = 入场价 × (1 - stop_pct/100)；止盈 = 入场价 × (1 + target_pct/100)
- 日内高低价同时触及止盈止损时，保守按止损先成交（与 strategy_sim.walk_exits 一致）
- 跳空：开盘价越过止损/止盈时按开盘价成交
- 到期（hold_max 个交易日，含入场日）未触发 → 收盘退出（TIME）
- 数据尽头未到期 → 收盘退出（DATA_END）
- 成本：每笔往返扣 cost_pct（ETF 无印花税，默认 0.05%）

用法：
    python3 scripts/ashare/backtest/capitulation_sim.py \
        --data-dir data/ashare/index_bars_full --output-dir reports/

输出：reports/ashare_capitulation_backtest_YYYYMMDD.md + 默认参数成交明细 CSV。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from itertools import product
from pathlib import Path

import pandas as pd

_REPO_ROOT = Path(__file__).resolve().parents[3]

# 信号默认参数
LOW_WIN = 120
LOW_BAND = 0.03
DROP_TH = -2.0
VOL_TH = 1.2
VOL_WIN = 20

# 交易默认参数
STOP_PCT = 4.0
TARGET_PCT = 8.0
HOLD_MAX = 15
COST_PCT = 0.05

# 网格
GRID_STOP = [2.0, 3.0, 4.0, 5.0]
GRID_TARGET = [4.0, 6.0, 8.0, 10.0]
GRID_HOLD = [10, 15, 20]

INDICES = [("sh000001", "上证指数"), ("sz399006", "创业板指"), ("sh000688", "科创50")]


def find_signals(
    df: pd.DataFrame,
    low_win: int = LOW_WIN,
    low_band: float = LOW_BAND,
    drop_th: float = DROP_TH,
    vol_th: float | None = VOL_TH,
    vol_win: int = VOL_WIN,
    vol_below: float | None = None,
) -> pd.Series:
    """低位+大跌+量能条件 的信号序列（无前视）。

    vol_th：量比 ≥ vol_th 才触发（放量组）；vol_below：量比 < vol_below 才触发
    （缩量对照组）；两者都 None 则不做量能过滤。
    """
    close = df["close"].astype(float)
    amount = df["amount"].astype(float)
    ret = close.pct_change() * 100
    low_ref = close.shift(1).rolling(low_win).min()
    vol_ref = amount.shift(1).rolling(vol_win).mean()
    cond = (close <= low_ref * (1 + low_band)) & (ret <= drop_th)
    vr = amount / vol_ref
    if vol_th is not None:
        cond &= vr >= vol_th
    if vol_below is not None:
        cond &= vr < vol_below
    return cond.fillna(False)


def simulate_trades(
    df: pd.DataFrame,
    sig: pd.Series,
    stop_pct: float = STOP_PCT,
    target_pct: float = TARGET_PCT,
    hold_max: int = HOLD_MAX,
    cost_pct: float = COST_PCT,
) -> list[dict]:
    """按信号序列模拟交易（次日开盘入场，单笔持仓，止损优先）。"""
    n = len(df)
    opens = df["open"].to_numpy(dtype=float)
    highs = df["high"].to_numpy(dtype=float)
    lows = df["low"].to_numpy(dtype=float)
    closes = df["close"].to_numpy(dtype=float)
    dates = df["date"].tolist()
    sig_idx = list(sig[sig].index)
    trades: list[dict] = []
    next_free = 0  # 持仓期内的信号跳过
    for i in sig_idx:
        if i < next_free or i + 1 >= n:
            continue
        entry_idx = i + 1
        entry = float(opens[entry_idx])
        stop = round(entry * (1 - stop_pct / 100), 2)
        target = round(entry * (1 + target_pct / 100), 2)
        last_allowed = min(entry_idx + hold_max - 1, n - 1)
        exit_idx, exit_price, reason = last_allowed, float(closes[last_allowed]), "TIME"
        for j in range(entry_idx, last_allowed + 1):
            o, h, l, c = opens[j], highs[j], lows[j], closes[j]
            if o <= stop:  # 低开破止损
                exit_idx, exit_price, reason = j, float(o), "STOP"
                break
            if o >= target:  # 高开过止盈
                exit_idx, exit_price, reason = j, float(o), "TARGET"
                break
            if l <= stop:  # 同 K 线止损优先
                exit_idx, exit_price, reason = j, stop, "STOP"
                break
            if h >= target:
                exit_idx, exit_price, reason = j, target, "TARGET"
                break
        else:
            if last_allowed < n - 1:
                pass  # TIME（已在循环外赋值）
        if exit_idx == last_allowed and reason == "TIME" and last_allowed == n - 1 and hold_max > (last_allowed - entry_idx + 1):
            reason = "DATA_END"
        ret_pct = (exit_price / entry - 1) * 100 - cost_pct
        trades.append(
            {
                "signal_date": str(pd.Timestamp(dates[i]).date()),
                "entry_date": str(pd.Timestamp(dates[entry_idx]).date()),
                "entry_price": round(entry, 2),
                "exit_date": str(pd.Timestamp(dates[exit_idx]).date()),
                "exit_price": round(exit_price, 2),
                "exit_reason": reason,
                "hold_days": exit_idx - entry_idx + 1,
                "ret_pct": round(ret_pct, 3),
            }
        )
        next_free = exit_idx + 1
    return trades


def summarize(trades: list[dict]) -> dict:
    """交易列表 → 统计指标（t 值手算，无 scipy 依赖）。"""
    n = len(trades)
    if n == 0:
        return {"n": 0, "win_rate": None, "avg_pct": None, "median_pct": None, "t_stat": None}
    rets = pd.Series([t["ret_pct"] for t in trades], dtype=float)
    mean = rets.mean()
    std = rets.std(ddof=1) if n > 1 else 0.0
    t = float(mean / (std / n**0.5)) if std and n > 1 else None
    return {
        "n": n,
        "win_rate": float((rets > 0).mean()),
        "avg_pct": float(mean),
        "median_pct": float(rets.median()),
        "t_stat": t,
        "total_pct": float(rets.sum()),
        "worst_pct": float(rets.min()),
        "best_pct": float(rets.max()),
    }


def equity_curve(trades: list[dict], fraction: float = 0.2) -> dict:
    """每笔固定投入权益的 fraction 仓位，复利净值曲线 → 总收益与最大回撤。"""
    eq = 1.0
    peak = 1.0
    mdd = 0.0
    for t in trades:
        eq *= 1 + fraction * t["ret_pct"] / 100
        peak = max(peak, eq)
        mdd = min(mdd, eq / peak - 1)
    return {"total_return_pct": (eq - 1) * 100, "max_drawdown_pct": mdd * 100}


def _fmt_pct(x: float | None, digits: int = 2) -> str:
    return "—" if x is None else f"{x:+.{digits}f}%"


def _fmt_wr(x: float | None) -> str:
    return "—" if x is None else f"{x * 100:.0f}%"


def _fmt_t(x: float | None) -> str:
    return "—" if x is None else f"{x:.2f}"


def render_markdown(results: dict, date_str: str) -> str:
    lines = [
        f"# 指数恐慌出清反弹信号回测（{date_str}）",
        "",
        "> 信号：指数 120 日低位（收盘 ≤ 前 120 日最低收盘 ×1.03）+ 单日跌 ≥2% + 量比 ≥1.2"
        "（恐慌放量）。次日开盘入场，止损/止盈/到期退出，同 K 线止损优先。",
        "> 对照组：全信号（不滤量）与缩量组（量比<0.8）——缩量组在五个指数历史上已被证伪。",
        "",
        "## 量能条件对照（默认参数：止损 4% / 止盈 8% / 持有 15 日）",
        "",
        "| 指数 | 量能组 | 次数 | 胜率 | 均值 | 中位 | t 值 | 最差 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for idx_name, groups in results["vol_compare"].items():
        for gname, s in groups.items():
            lines.append(
                f"| {idx_name} | {gname} | {s['n']} | "
                f"{_fmt_wr(s['win_rate'])} | "
                f"{_fmt_pct(s['avg_pct'])} | {_fmt_pct(s['median_pct'])} | "
                f"{_fmt_t(s['t_stat'])} | {_fmt_pct(s['worst_pct'])} |"
            )
    lines += [
        "",
        "## 参数网格（放量组，按 |t| 排序前 12 行）",
        "",
        "| 指数 | 止损% | 止盈% | 持有 | 次数 | 胜率 | 均值 | t 值 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    rows = []
    for idx_name, grid in results["grid"].items():
        for g in grid:
            rows.append((idx_name, g))
    rows.sort(key=lambda x: abs(x[1]["t_stat"] or 0), reverse=True)
    for idx_name, g in rows[:12]:
        lines.append(
            f"| {idx_name} | {g['stop']} | {g['target']} | {g['hold']} | {g['n']} | "
            f"{_fmt_wr(g['win_rate'])} | "
            f"{_fmt_pct(g['avg_pct'])} | {_fmt_t(g['t_stat'])} |"
        )
    lines += [
        "",
        "## 默认参数组合（止损 4% / 止盈 8% / 持有 15 日，20% 仓位复利）",
        "",
        "| 指数 | 次数 | 胜率 | 均值 | t 值 | 净值总收益 | 最大回撤 |",
        "|---|---|---|---|---|---|---|",
    ]
    for idx_name, d in results["default"].items():
        s, eq = d["summary"], d["equity"]
        lines.append(
            f"| {idx_name} | {s['n']} | "
            f"{_fmt_wr(s['win_rate'])} | "
            f"{_fmt_pct(s['avg_pct'])} | {_fmt_t(s['t_stat'])} | "
            f"{_fmt_pct(eq['total_return_pct'])} | {eq['max_drawdown_pct']:.1f}% |"
        )
    lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="指数恐慌出清反弹信号回测")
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
    results: dict = {"vol_compare": {}, "grid": {}, "default": {}}
    all_trades_rows: list[dict] = []

    for code, name in INDICES:
        path = data_dir / f"{code}.csv"
        if not path.exists():
            print(f"警告: 缺 {path}，跳过 {name}", file=sys.stderr)
            continue
        df = pd.read_csv(path, parse_dates=["date"]).sort_values("date").reset_index(drop=True)

        # 量能对照组（默认交易参数）
        groups = {}
        for gname, kw in [
            ("放量≥1.2", {"vol_th": 1.2}),
            ("全信号（不滤量）", {"vol_th": None}),
            ("缩量<0.8", {"vol_th": None, "vol_below": 0.8}),
        ]:
            sig = find_signals(df, **kw)
            trades = simulate_trades(df, sig)
            groups[gname] = summarize(trades)
        results["vol_compare"][name] = groups

        # 参数网格（放量组）
        sig = find_signals(df)
        grid = []
        for stop, target, hold in product(GRID_STOP, GRID_TARGET, GRID_HOLD):
            trades = simulate_trades(df, sig, stop_pct=stop, target_pct=target, hold_max=hold)
            s = summarize(trades)
            if s["n"] and s["n"] >= 3:
                grid.append({"stop": stop, "target": target, "hold": hold, **s})
        results["grid"][name] = grid

        # 默认参数（含净值曲线与成交明细）
        trades = simulate_trades(df, sig)
        results["default"][name] = {
            "summary": summarize(trades),
            "equity": equity_curve(trades),
        }
        for t in trades:
            all_trades_rows.append({"index": name, **t})

    date_str = datetime.now().strftime("%Y%m%d")
    md = render_markdown(results, date_str)
    (out_dir / f"ashare_capitulation_backtest_{date_str}.md").write_text(md, encoding="utf-8")
    if all_trades_rows:
        pd.DataFrame(all_trades_rows).to_csv(
            out_dir / f"ashare_capitulation_trades_{date_str}.csv", index=False, encoding="utf-8-sig"
        )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_capitulation_backtest_{date_str}.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
