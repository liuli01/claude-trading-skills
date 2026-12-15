"""大跌次日低开买观察哨（上证规则，36年验证）。

规则：T日上证收盘跌≥3% + T+1 低开（开盘<昨收）→ T+1 开盘买入
上证50ETF(510050)/沪深300ETF(510300)，T+2 收盘卖出。
验证（357次/36年）：胜率57%、均值+0.69%、t=2.57。与 RISK_ON/VCP 无关，
是系统中触发频率最高的已验证买入规则（约10次/年）。

两种模式：
- close（15:35）：当日跌≥3% → WATCH_TOMORROW（明早低开即执行）
- preview（09:26）：昨日跌≥3% + 今晨低开 → TRIGGERED（今日开盘买）

用法：
    python3 scripts/ashare/dip_next_open_watch.py --mode close --output-dir reports/
    python3 scripts/ashare/dip_next_open_watch.py --mode preview --output-dir reports/
输出：reports/ashare_dip_watch_YYYYMMDD.{md,json}；恒退出 0。
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

import pandas as pd

_REPO_ROOT = Path(__file__).resolve().parents[2]

# (symbol, name, drop_th, level, note)
INDICES = [
    ("sh000001", "上证指数", -3.0, "可执行", "上证357次/57%/+0.69%/t=2.57；买510300/510050"),
    ("sz399006", "创业板指", -3.0, "观察级", "创业板108次/56%/+0.55%/t=1.58（-4%档更强：55次/60%/+1.06%/t=1.86）；买159915"),
    # 科创50同规则各阈值均为负（-2~-4%：-0.41~-0.05%），不纳入
]

RULE_TEXT = (
    "规则：指数跌≥3% + 次日低开 → 次日开盘买对应ETF（上证:510300/510050，"
    "创业板:159915），再下一交易日收盘卖。上证可执行级（357次/57%/+0.69%/t=2.57）；"
    "创业板观察级（108次/56%/+0.55%/t=1.58）；科创50同规则为负，不适用。"
    "与 RISK_ON/VCP 无关，独立执行；观察哨仅提示。"
)


def evaluate_close(df: pd.DataFrame, drop_th: float = -3.0) -> dict:
    df = df.sort_values("date").reset_index(drop=True)
    if len(df) < 3:
        return {"state": "QUIET", "note": "数据不足"}
    day_pct = (df["close"].astype(float).iloc[-1] / df["close"].astype(float).iloc[-2] - 1) * 100
    if day_pct <= drop_th:
        return {
            "state": "WATCH_TOMORROW",
            "day_pct": round(day_pct, 2),
            "advice": f"今日上证 {day_pct:+.2f}%（≥3%大跌）：明早若低开，开盘买 510300/510050",
        }
    return {"state": "QUIET", "day_pct": round(day_pct, 2)}


def evaluate_preview(df: pd.DataFrame, today_gap: float, drop_th: float = -3.0) -> dict:
    df = df.sort_values("date").reset_index(drop=True)
    if len(df) < 3:
        return {"state": "QUIET", "note": "数据不足"}
    # bars 末根为昨日
    day_pct = (df["close"].astype(float).iloc[-1] / df["close"].astype(float).iloc[-2] - 1) * 100
    if day_pct <= drop_th and today_gap < 0:
        return {
            "state": "TRIGGERED",
            "day_pct": round(day_pct, 2),
            "gap": round(today_gap, 2),
            "advice": (
                f"昨日上证 {day_pct:+.2f}% + 今晨低开 {today_gap:+.2f}%："
                "**开盘买入 510300/510050，下一交易日收盘卖出**"
                "（36年357次/胜率57%/均值+0.69%/t=2.57）；仓位≤20%"
            ),
        }
    return {"state": "QUIET", "day_pct": round(day_pct, 2), "gap": round(today_gap, 2)}


def fetch_gap(symbol: str) -> float | None:
    url = f"https://qt.gtimg.cn/q={symbol}"
    raw = urllib.request.urlopen(url, timeout=15).read().decode("gbk", "replace")
    try:
        f = raw.split("~")
        prev, opn = float(f[4]), float(f[5])
        if prev > 0 and opn > 0:
            return round((opn / prev - 1) * 100, 2)
    except (ValueError, IndexError):
        pass
    return None


def render_markdown(results: dict, mode: str, date_str: str) -> str:
    lines = [
        f"# 大跌次日低开哨（{date_str}，{'收盘预警' if mode == 'close' else '盘前判定'}）",
        "",
        f"> {RULE_TEXT}",
        "",
    ]
    for name, st in results.items():
        lines.append(f"- **{name}**：{st['state']}（{st.get('day_pct', '—')}%）——{st.get('advice', '无信号')}")
    lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="大跌次日低开买观察哨")
    parser.add_argument("--mode", choices=["close", "preview"], default="close")
    parser.add_argument("--output-dir", default=str(_REPO_ROOT / "reports"))
    parser.add_argument("--bars-dir", default=str(_REPO_ROOT / "data" / "ashare" / "index_bars"))
    parser.add_argument("--today-gap", type=float, help="今晨缺口%（preview 用；缺省自动获取）")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    results: dict = {}
    for sym, name, drop_th, level, note in INDICES:
        p = Path(args.bars_dir) / f"{sym}.csv"
        if not p.exists():
            continue
        bars = pd.read_csv(p, parse_dates=["date"])
        if args.mode == "close":
            st = evaluate_close(bars, drop_th)
        else:
            gap = args.today_gap if args.today_gap is not None else fetch_gap(sym)
            st = {"state": "QUIET", "note": "缺口获取失败"} if gap is None else evaluate_preview(bars, gap, drop_th)
        st["level"] = level
        st["note_stats"] = note
        results[f"{name}（{level}）"] = st

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(results, args.mode, date_str)
    (out_dir / f"ashare_dip_watch_{date_str}.md").write_text(md, encoding="utf-8")
    (out_dir / f"ashare_dip_watch_{date_str}.json").write_text(
        json.dumps({"date": date_str, "mode": args.mode, "indices": results}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
