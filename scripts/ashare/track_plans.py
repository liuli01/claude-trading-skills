"""A股突破计划执行跟踪器：从计划 JSON + 日线确定性推导 buy-stop 计划状态。

闭环「计划 → 成交 → 出场」：读取最近 TRACK_WINDOW_DAYS 自然日内的
reports/ashare_breakout_plans_*.json，结合日线重放每个计划的 buy-stop 状态机：

- PENDING：未上穿 pivot，仍在有效期（valid_days，默认 10 个交易日）
- FILLED：已成交（开盘 ≥ pivot 按开盘价、盘中上穿按 pivot）；混合锚定止损
  stop = max(pivot×(1−stop_pct), 成交价×0.93)（与 breakout_plan.stop_for_fill 一致）
- EXITED：stop / 2R / 3R / T+20 出场（复用回测 walk_exits，保守口径止损优先）
- EXPIRED：有效期过未成交；CANCELLED：开盘超追高上限放弃

状态完全由 计划JSON + 日线 确定性重放，无需额外状态文件。
一字涨停日不成交（与回测口径一致）。

用法：
    # 在线（data_layer 缓存 + 增量拉取）
    python3 scripts/ashare/track_plans.py --output-dir reports/

    # 离线（指定日线目录，列含 date/open/high/low/close）
    python3 scripts/ashare/track_plans.py --bars-dir data/ashare/backtest/hs300/bars

输出：reports/ashare_plan_tracker_YYYYMMDD.{md,json}
退出码：0 成功；1 无计划文件。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

_REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO_ROOT / "scripts" / "ashare"))
sys.path.insert(0, str(_REPO_ROOT / "scripts" / "ashare" / "backtest"))

import strategy_sim as ssim  # noqa: E402

TRACK_WINDOW_DAYS = 45  # 跟踪窗口（自然日）：10 交易日有效期 + 20 交易日持有期 + 余量
MAX_HOLD = ssim.MAX_HOLD


def load_plans(
    reports_dir: Path, today: pd.Timestamp, window_days: int = TRACK_WINDOW_DAYS
) -> list[dict]:
    """读窗口内所有突破计划 JSON，展开为计划行（注入 plan_date）。"""
    plans: list[dict] = []
    for f in sorted(reports_dir.glob("ashare_breakout_plans_*.json")):
        try:
            payload = json.loads(f.read_text(encoding="utf-8"))
            plan_date = pd.Timestamp(datetime.strptime(str(payload["date"]), "%Y%m%d").date())
        except (ValueError, KeyError, json.JSONDecodeError):
            continue
        if (today - plan_date).days > window_days:
            continue
        for p in payload.get("plans", []):
            plans.append({"plan_date": str(plan_date.date()), **p})
    return plans


def track_plan(plan: dict, bars: pd.DataFrame) -> dict:
    """确定性重放单个计划状态。bars 需覆盖计划日及之后（含之前至少一根）。

    plan 需含 plan_date/code/entry(=pivot)/stop_pct；可选 chase_cap_pct/valid_days。
    """
    code = str(plan["code"])
    pivot = float(plan["entry"])
    sp = float(plan["stop_pct"])
    chase = plan.get("chase_cap_pct")
    valid = int(plan.get("valid_days") or 10)
    plan_date = pd.Timestamp(plan["plan_date"])
    res: dict = {
        "plan_date": str(plan_date.date()),
        "code": code,
        "name": plan.get("name"),
        "pivot": pivot,
        "stop_pct": sp,
        "actionable": plan.get("actionable"),
    }

    bars = bars.sort_values("date").reset_index(drop=True)
    prior = bars.index[bars["date"] <= plan_date]
    if len(prior) == 0:
        return {**res, "status": "NO_DATA"}
    sig_idx = int(prior[-1])
    n = len(bars)
    opens = bars["open"].to_numpy(dtype=float)
    highs = bars["high"].to_numpy(dtype=float)
    lows = bars["low"].to_numpy(dtype=float)
    closes = bars["close"].to_numpy(dtype=float)

    # ── 扫描 buy-stop 成交（有效期 valid 个交易日）──
    entry_idx: int | None = None
    entry = 0.0
    cancelled = False
    for j in range(sig_idx + 1, min(sig_idx + 1 + valid, n)):
        o, h, l, c = opens[j], highs[j], lows[j], closes[j]
        if h < pivot:
            continue
        if ssim._is_one_word_limit_up(code, closes[j - 1], o, h, l, c):
            continue  # 一字涨停买不进，继续等
        if o >= pivot:
            if chase is not None and o > pivot * (1 + float(chase) / 100):
                cancelled = True  # 开盘超追高上限，放弃
                break
            entry_idx, entry = j, float(o)
        else:
            entry_idx, entry = j, float(pivot)
        break

    if entry_idx is None:
        if cancelled:
            return {**res, "status": "CANCELLED"}
        days_left = valid - ((n - 1) - sig_idx)
        if days_left > 0:
            return {**res, "status": "PENDING", "days_left": days_left}
        return {**res, "status": "EXPIRED"}

    # ── 已成交：混合锚定止损（max(pivot×(1−sp), 成交价×0.93)），复用回测出场推进 ──
    stop = round(max(pivot * (1 - sp / 100), entry * (1 - 0.07)), 2)
    risk = entry - stop
    target_2r = entry + 2 * risk
    target_3r = entry + 3 * risk
    exit_idx, exit_reason, exit_price = ssim.walk_exits(
        opens, highs, lows, closes, entry_idx, stop, target_2r, target_3r
    )
    hold_days = exit_idx - entry_idx
    risk_pct = risk / entry * 100
    filled = {
        **res,
        "entry_date": str(pd.Timestamp(bars["date"].iloc[entry_idx]).date()),
        "entry_price": round(entry, 2),
        "stop": stop,
        "target_2r": round(target_2r, 2),
        "target_3r": round(target_3r, 2),
        "hold_days": hold_days,
    }
    if exit_reason == "T+20" and exit_idx == n - 1 and hold_days < MAX_HOLD:
        # 数据到头但未触发出场 → 仍持仓
        unreal = (closes[-1] / entry - 1) * 100 - 0.10
        return {
            **filled,
            "status": "FILLED",
            "last_close": round(float(closes[-1]), 2),
            "unrealized_r": round(unreal / risk_pct, 2),
        }
    r_pct = (exit_price / entry - 1) * 100 - 0.10
    return {
        **filled,
        "status": "EXITED",
        "exit_date": str(pd.Timestamp(bars["date"].iloc[exit_idx]).date()),
        "exit_price": round(float(exit_price), 2),
        "exit_reason": exit_reason,
        "r_multiple": round(r_pct / risk_pct, 2),
    }


def render_markdown(states: list[dict], date_str: str) -> str:
    lines = [
        f"# A股突破计划跟踪（{date_str}）",
        "",
        "> buy-stop 挂单状态机：PENDING 待成交 / FILLED 持仓中 / EXITED 已平仓 / "
        "EXPIRED 逾期未成交 / CANCELLED 追高放弃。止损锚定成交价。",
        "",
    ]
    filled = [s for s in states if s["status"] == "FILLED"]
    pending = [s for s in states if s["status"] == "PENDING"]
    exited = [s for s in states if s["status"] == "EXITED"]
    dead = [s for s in states if s["status"] in ("EXPIRED", "CANCELLED", "NO_DATA")]

    def _flag(s: dict) -> str:
        return "" if s.get("actionable") else "（观望单）"

    if filled:
        lines += [
            "## 持仓中",
            "",
            "| 计划日 | 代码 | 名称 | 成交日 | 成交价 | 止损 | 2R | 3R | 最新收盘 | 浮动R | 持有天数 |",
            "|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        for s in filled:
            lines.append(
                f"| {s['plan_date']} | {s['code']} | {s['name']}{_flag(s)} | {s['entry_date']} "
                f"| {s['entry_price']} | {s['stop']} | {s['target_2r']} | {s['target_3r']} "
                f"| {s['last_close']} | {s['unrealized_r']} | {s['hold_days']} |"
            )
        lines.append("")
    if pending:
        lines += ["## 待成交", "", "| 计划日 | 代码 | 名称 | 挂单价 | 剩余有效天数 |", "|---|---|---|---|---|---|"]
        for s in pending:
            lines.append(
                f"| {s['plan_date']} | {s['code']} | {s['name']}{_flag(s)} | {s['pivot']} | {s['days_left']} |"
            )
        lines.append("")
    if exited:
        lines += [
            "## 已平仓",
            "",
            "| 计划日 | 代码 | 名称 | 成交日 | 出场日 | 出场价 | 原因 | R |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for s in exited:
            lines.append(
                f"| {s['plan_date']} | {s['code']} | {s['name']}{_flag(s)} | {s['entry_date']} "
                f"| {s['exit_date']} | {s['exit_price']} | {s['exit_reason']} | {s['r_multiple']} |"
            )
        lines.append("")
    if dead:
        lines += ["## 已失效", ""]
        for s in dead:
            label = {"EXPIRED": "逾期未成交", "CANCELLED": "追高放弃", "NO_DATA": "无数据"}[s["status"]]
            lines.append(f"- {s['plan_date']} {s['code']} {s['name']}{_flag(s)}：{label}")
        lines.append("")
    if not states:
        lines.append("窗口内无计划。")
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股突破计划执行跟踪器")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--plans-dir", default="reports", help="计划 JSON 所在目录")
    parser.add_argument("--bars-dir", help="离线日线目录（默认走 data_layer 在线缓存）")
    parser.add_argument("--window-days", type=int, default=TRACK_WINDOW_DAYS)
    parser.add_argument("--bar-source", default="tx", choices=["em", "tx", "auto"])
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    today = pd.Timestamp.now().normalize()
    plans_dir = Path(args.plans_dir)
    plans = load_plans(plans_dir, today, args.window_days)
    if not plans:
        if list(plans_dir.glob("ashare_breakout_plans_*.json")):
            # 计划文件存在但窗口内无可跟踪计划（空仓日/全部失效）→ 正常出空报告
            states: list[dict] = []
            date_str = datetime.now().strftime("%Y%m%d")
            out_dir = Path(args.output_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
            md = render_markdown(states, date_str)
            (out_dir / f"ashare_plan_tracker_{date_str}.md").write_text(md, encoding="utf-8")
            (out_dir / f"ashare_plan_tracker_{date_str}.json").write_text(
                json.dumps({"date": date_str, "plans": []}, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            print("窗口内无可跟踪计划（空仓日）")
            return 0
        print("错误: 窗口内无突破计划，请先运行 plan_breakouts", file=sys.stderr)
        return 1

    bars_map: dict[str, pd.DataFrame] = {}
    if args.bars_dir:
        for p in Path(args.bars_dir).glob("*.csv"):
            df = pd.read_csv(p)
            df["date"] = pd.to_datetime(df["date"])
            bars_map[p.stem] = df.sort_values("date").reset_index(drop=True)
    else:
        import data_layer as dl

    states: list[dict] = []
    for plan in plans:
        code = str(plan["code"])
        if args.bars_dir:
            bars = bars_map.get(code)
            if bars is None:
                states.append({**plan, "status": "NO_DATA"})
                continue
        else:
            bars = dl.get_daily_bars(code, days=120, source=args.bar_source)
            if bars.empty:
                states.append({**plan, "status": "NO_DATA"})
                continue
        states.append(track_plan(plan, bars))

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(states, date_str)
    (out_dir / f"ashare_plan_tracker_{date_str}.md").write_text(md, encoding="utf-8")
    (out_dir / f"ashare_plan_tracker_{date_str}.json").write_text(
        json.dumps({"date": date_str, "plans": states}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    counts: dict[str, int] = {}
    for s in states:
        counts[s["status"]] = counts.get(s["status"], 0) + 1
    print(f"跟踪 {len(states)} 个计划: " + "、".join(f"{k}:{v}" for k, v in sorted(counts.items())))
    print(md)
    print(f"报告已保存: {out_dir}/ashare_plan_tracker_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
