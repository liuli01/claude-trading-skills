"""修复方向验证：突破确认价入场 / entry 锚定止损。

针对基线回测（strategy_sim，平均 R -0.183）诊断出的两个根因：
1. 入场追高：信号次日开盘相对 pivot 中位 +5% —— 改为突破确认价入场：
   - breakout：信号后 10 个交易日内 high ≥ pivot 才成交（开盘高于 pivot 按开盘价，
     盘中上穿按 pivot 价；一字涨停日不可成交继续等；可选追高上限，开盘超上限放弃）
   - vol_confirm：close > pivot 且当日量 ≥ 1.5×前20日均量（不含当日）才确认，
     确认日次日开盘入场
2. 止损锚定错位：止损从 pivot 算导致真实风险约标称 2 倍 —— 可选 entry 锚定止损
   （stop = entry×(1−stop_pct)，risk = entry−stop 恰为标称风险）

用法：
    python3 scripts/ashare/backtest/strategy_fix_sim.py --output-dir reports/
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "ashare" / "backtest"))
sys.path.insert(0, str(REPO_ROOT / "skills" / "ashare-breakout-planner" / "scripts"))

import breakout_plan as bp  # noqa: E402
import strategy_sim as ssim  # noqa: E402

BARS_DIR = REPO_ROOT / "data" / "ashare" / "backtest" / "hs300" / "bars"
DEFAULT_EVENTS = REPO_ROOT / "data" / "ashare" / "backtest" / "signal_events_20261207.csv"
DEFAULT_GATE = REPO_ROOT / "data" / "ashare" / "backtest" / "gate_daily.csv"
DEFAULT_GLOBAL = REPO_ROOT / "data" / "ashare" / "backtest" / "global_signal_daily.csv"
EXPIRY_DAYS = 10  # 突破确认有效期（交易日）
VOL_MULT = 1.5  # 放量确认倍数（相对前 20 日均量）

# 变体矩阵：entry_mode × stop_anchor（×追高上限）
VARIANTS: dict[str, dict] = {
    "baseline_次日开盘+pivot止损": dict(entry_mode="next_open", stop_anchor="pivot"),
    "A_突破确认入场": dict(entry_mode="breakout", stop_anchor="pivot"),
    "A2_突破确认+追高上限5pct": dict(entry_mode="breakout", stop_anchor="pivot", chase_cap_pct=5.0),
    "B_entry锚定止损": dict(entry_mode="next_open", stop_anchor="entry"),
    "AB_突破入场+entry止损": dict(entry_mode="breakout", stop_anchor="entry"),
    "C_放量收盘确认": dict(entry_mode="vol_confirm", stop_anchor="pivot"),
    "BM_次日开盘+混合锚定": dict(entry_mode="next_open", stop_anchor="mixed"),
    "ABM_突破入场+混合锚定": dict(entry_mode="breakout", stop_anchor="mixed"),
}

MIXED_MAX_RISK_PCT = 7.0  # 混合锚定真实风险封顶：max(pivot止损, entry×(1−7%))


def find_breakout_entry(
    code: str,
    sig_idx: int,
    bars: pd.DataFrame,
    pivot: float,
    expiry: int = EXPIRY_DAYS,
    chase_cap_pct: float | None = None,
) -> tuple[int, float] | None:
    """挂单价入场：信号后 expiry 个交易日内首个 high ≥ pivot 的日子成交。

    开盘 ≥ pivot → 按开盘价；盘中上穿 → 按 pivot 价。
    一字涨停日（o==h==l==c 且 ≥ 涨停）买不进 → 当日跳过继续等。
    chase_cap_pct 设定后，开盘超 pivot×(1+cap/100) → 放弃该交易（None）。
    返回 (entry_idx, entry_price) 或 None。
    """
    n = len(bars)
    opens = bars["open"].to_numpy(dtype=float)
    highs = bars["high"].to_numpy(dtype=float)
    lows = bars["low"].to_numpy(dtype=float)
    closes = bars["close"].to_numpy(dtype=float)
    for j in range(sig_idx + 1, min(sig_idx + 1 + expiry, n)):
        o, h, l, c = opens[j], highs[j], lows[j], closes[j]
        if h < pivot:
            continue
        if ssim._is_one_word_limit_up(code, closes[j - 1], o, h, l, c):
            continue  # 涨停一字板买不进，等下一日
        if o >= pivot:
            if chase_cap_pct is not None and o > pivot * (1 + chase_cap_pct / 100):
                return None  # 追高超限，放弃
            return j, float(o)
        return j, float(pivot)
    return None


def find_volume_confirm_entry(
    sig_idx: int,
    bars: pd.DataFrame,
    pivot: float,
    vol_mult: float = VOL_MULT,
    expiry: int = EXPIRY_DAYS,
) -> tuple[int, float] | None:
    """放量收盘确认：close > pivot 且当日量 ≥ vol_mult × 前 20 日均量（不含当日）。

    确认日次日开盘入场；入场日一字涨停则继续等下一次确认。
    返回 (entry_idx, entry_price) 或 None。
    """
    n = len(bars)
    opens = bars["open"].to_numpy(dtype=float)
    highs = bars["high"].to_numpy(dtype=float)
    lows = bars["low"].to_numpy(dtype=float)
    closes = bars["close"].to_numpy(dtype=float)
    vols = bars["volume_lots"].to_numpy(dtype=float)
    for j in range(sig_idx + 1, min(sig_idx + 1 + expiry, n)):
        if j < 20 or closes[j] <= pivot:
            continue
        ma20 = vols[j - 20 : j].mean()
        if not np.isfinite(ma20) or ma20 <= 0 or vols[j] < vol_mult * ma20:
            continue
        entry_idx = j + 1
        if entry_idx >= n:
            return None
        if ssim._is_one_word_limit_up(
            "", closes[entry_idx - 1],
            opens[entry_idx], highs[entry_idx], lows[entry_idx], closes[entry_idx],
        ):
            continue  # 次日一字涨停买不进，等下一次确认
        return entry_idx, float(opens[entry_idx])
    return None


def simulate_variant(
    code: str,
    sig_idx: int,
    bars: pd.DataFrame,
    pivot: float,
    final_depth_pct: float | None,
    entry_mode: str = "next_open",
    stop_anchor: str = "pivot",
    chase_cap_pct: float | None = None,
) -> dict | None:
    """按变体口径模拟单笔交易，返回与 strategy_sim.simulate_trade 相同结构。

    entry_mode: next_open（基线）/ breakout（挂单价）/ vol_confirm（放量收盘确认）
    stop_anchor: pivot（基线）/ entry（止损锚定入场价，恢复标称风险）
    """
    if pivot is None or pd.isna(pivot) or pivot <= 0:
        return None
    n = len(bars)
    opens = bars["open"].to_numpy(dtype=float)
    highs = bars["high"].to_numpy(dtype=float)
    lows = bars["low"].to_numpy(dtype=float)
    closes = bars["close"].to_numpy(dtype=float)

    if entry_mode == "next_open":
        entry_idx = sig_idx + 1
        if entry_idx >= n:
            return None
        entry = float(opens[entry_idx])
        if entry <= 0:
            return None
        if ssim._is_one_word_limit_up(
            code, closes[sig_idx],
            opens[entry_idx], highs[entry_idx], lows[entry_idx], closes[entry_idx],
        ):
            return None
    elif entry_mode == "breakout":
        res = find_breakout_entry(code, sig_idx, bars, pivot, chase_cap_pct=chase_cap_pct)
        if res is None:
            return None
        entry_idx, entry = res
    elif entry_mode == "vol_confirm":
        res = find_volume_confirm_entry(sig_idx, bars, pivot)
        if res is None:
            return None
        entry_idx, entry = res
    else:
        raise ValueError(f"未知 entry_mode: {entry_mode}")

    fd = final_depth_pct if final_depth_pct and not pd.isna(final_depth_pct) else 5.0
    sp = bp.stop_pct(fd)
    if stop_anchor == "pivot":
        stop = round(pivot * (1 - sp / 100), 2)
    elif stop_anchor == "entry":
        stop = round(entry * (1 - sp / 100), 2)
    elif stop_anchor == "mixed":
        # pivot 锚定为底（技术位），真实风险封顶 MIXED_MAX_RISK_PCT
        stop = round(
            max(pivot * (1 - sp / 100), entry * (1 - MIXED_MAX_RISK_PCT / 100)), 2
        )
    else:
        raise ValueError(f"未知 stop_anchor: {stop_anchor}")
    risk = entry - stop
    if risk <= 0:
        return None
    exit_idx, exit_reason, exit_price = ssim.walk_exits(
        opens, highs, lows, closes, entry_idx, stop, entry + 2 * risk, entry + 3 * risk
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
        "entry_vs_pivot_pct": round((entry / pivot - 1) * 100, 2),
    }


def run_variant(
    events: pd.DataFrame,
    bars_map: dict[str, pd.DataFrame],
    gate_daily: pd.DataFrame,
    params: dict,
) -> list[dict]:
    """对去重后 VCP 事件按变体口径逐笔模拟（闸门 SEVERE 日不进场）。"""
    gate = gate_daily.copy()
    gate["date"] = pd.to_datetime(gate["date"]).dt.normalize()
    gate_map = dict(zip(gate["date"], gate["cap"]))
    trades: list[dict] = []
    for _, e in events.iterrows():
        bars = bars_map.get(e["code"])
        if bars is None:
            continue
        sig_date = pd.Timestamp(e["signal_date"]).normalize()
        if gate_map.get(sig_date, 100) <= 0:
            continue
        res = simulate_variant(
            str(e["code"]), int(e["idx"]), bars,
            float(e["pivot"]), e["final_depth_pct"], **params,
        )
        if res is None:
            continue
        res["signal_date"] = str(sig_date.date())
        trades.append(res)
    return trades


def render_markdown(results: dict[str, dict], risk_on: dict[str, dict], n_signals: int) -> str:
    """中文对比报告：全样本 + RISK_ON 子样本。"""
    lines = [
        "# A股链路修复方向验证（突破确认入场 / entry 锚定止损）",
        "",
        f"> 去重后 VCP 信号 {n_signals} 个；闸门 SEVERE 日不进场；friction 0.10%；"
        f"突破确认有效期 {EXPIRY_DAYS} 个交易日；放量确认 ≥{VOL_MULT}×前20日均量。",
        "> 基线 = strategy_sim 口径（次日开盘 + pivot 锚定止损）。",
        "",
        "## 全样本对比",
        "",
        "| 变体 | 成交笔数 | 胜率 | 平均R | 中位R | 累计R | 盈亏比 | 平均持有 | t值 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name, s in results.items():
        if not s.get("n"):
            lines.append(f"| {name} | 0 | - | - | - | - | - | - | - |")
            continue
        lines.append(
            f"| {name} | {s['n']} | {s['win_rate']}% | {s['avg_r']} | {s['median_r']} "
            f"| {s['total_r']} | {s['profit_factor']} | {s['avg_hold']} | {s['t_stat']} |"
        )
    lines += [
        "",
        "## RISK_ON 子样本（外盘过滤叠加）",
        "",
        "| 变体 | 成交笔数 | 胜率 | 平均R | 累计R | 盈亏比 | t值 |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, s in risk_on.items():
        if not s.get("n"):
            lines.append(f"| {name} | 0 | - | - | - | - | - |")
            continue
        lines.append(
            f"| {name} | {s['n']} | {s['win_rate']}% | {s['avg_r']} | {s['total_r']} "
            f"| {s['profit_factor']} | {s['t_stat']} |"
        )
    lines += ["", "## 出场原因分布（各变体）", ""]
    for name, s in results.items():
        if s.get("n"):
            dist = "、".join(f"{k}:{v}" for k, v in sorted(s["exit_reasons"].items(), key=lambda x: -x[1]))
            lines.append(f"- **{name}**：{dist}")
    lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="修复方向验证回测")
    parser.add_argument("--events", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--gate", type=Path, default=DEFAULT_GATE)
    parser.add_argument("--global-daily", type=Path, default=DEFAULT_GLOBAL)
    parser.add_argument("--bars-dir", type=Path, default=BARS_DIR)
    parser.add_argument("--gap", type=int, default=10)
    parser.add_argument("--output-dir", default="reports")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    for f, hint in ((args.events, ""), (args.gate, "，先运行 gate_replay.py"),
                    (args.global_daily, "，先运行 global_replay.py")):
        if not f.exists():
            print(f"错误: 缺少 {f}{hint}", file=sys.stderr)
            return 1

    events = pd.read_csv(args.events, dtype={"code": str})
    events = events[events["source"] == "vcp"].sort_values(["code", "idx"]).reset_index(drop=True)
    events = ssim.dedup_events(events, gap=args.gap)
    print(f"VCP 去重后 {len(events)} 个信号")

    bars_map: dict = {}
    for p in args.bars_dir.glob("*.csv"):
        df = pd.read_csv(p)
        df["date"] = pd.to_datetime(df["date"])
        bars_map[p.stem] = df.sort_values("date").reset_index(drop=True)
    gate = pd.read_csv(args.gate)
    gsig = pd.read_csv(args.global_daily)
    risk_on_dates = set(gsig.loc[gsig["syn_signal"] == "RISK_ON", "date"].astype(str))

    results: dict[str, dict] = {}
    risk_on: dict[str, dict] = {}
    all_trades: dict[str, list[dict]] = {}
    for name, params in VARIANTS.items():
        trades = run_variant(events, bars_map, gate, params)
        all_trades[name] = trades
        results[name] = ssim.summarize(trades)
        ro = [t for t in trades if t["signal_date"] in risk_on_dates]
        risk_on[name] = ssim.summarize(ro)
        print(f"{name}: 成交 {results[name].get('n', 0)} 笔，平均R {results[name].get('avg_r')}")

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = pd.Timestamp.now().strftime("%Y%m%d")
    md_path = out_dir / f"ashare_strategy_fix_{stamp}.md"
    md_path.write_text(render_markdown(results, risk_on, len(events)), encoding="utf-8")
    # 明细：各变体成交记录
    for name, trades in all_trades.items():
        if trades:
            safe = name.split("_")[0]
            pd.DataFrame(trades).to_csv(
                out_dir / f"ashare_strategy_fix_{safe}_{stamp}.csv", index=False, encoding="utf-8-sig"
            )
    print(f"报告: {md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
