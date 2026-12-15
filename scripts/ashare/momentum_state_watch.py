"""动量启动状态哨：价格≥60%区间分位 + 量比≥80%历史分位 → 指数10日动量。

回测（2026-12-15，全历史，状态进入日口径）：
- 科创50：111次、f10 +2.66%、t=3.5、胜率62%；分年 2021-2026 全正
- 创业板：330次、+1.79%、t=5.6、62%；熊年(2012/2017/2018/2024)为负
- 上证：822次、+1.52%、t=7.0、66%
含义：价格在120日区间高位（≥60%分位）且放量至极高历史分位（≥80%）
= 动量启动状态，买指数ETF持有10个交易日。最差单次 -13~-16%，熊年失效。

用法：python3 scripts/ashare/momentum_state_watch.py --output-dir reports/
输出：reports/ashare_momentum_state_YYYYMMDD.{md,json}；恒退出 0。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

_REPO_ROOT = Path(__file__).resolve().parents[2]

INDICES = [
    ("sh000001", "上证指数", "510300"),
    ("sz399006", "创业板指", "159915"),
    ("sh000688", "科创50", "588000"),
]
PRICE_MIN = 0.60
VOL_PCT_MIN = 0.80
POS_WIN = 120
VOL_PCT_WIN = 250

RULE_TEXT = (
    "规则：价格位置（120日区间）≥60%分位 + 量比（250日历史分位）≥80% → 动量启动状态。"
    "历史：科创50 111次/f10+2.66%/t=3.5/胜率62%；创业板330次/+1.79%/t=5.6；"
    "上证822次/+1.52%/t=7.0。执行：尾盘买对应ETF、10个交易日后收盘卖；"
    "熊年(2012/2017/2018/2024型)失效，最差-13~-16%，仓位≤20%。"
)


def evaluate(df: pd.DataFrame) -> dict:
    df = df.sort_values("date").reset_index(drop=True)
    if len(df) < 260:
        return {"state": "QUIET", "note": "数据不足"}
    h, l, c = df["high"].astype(float), df["low"].astype(float), df["close"].astype(float)
    v = df.get("amount", df.get("volume")).astype(float)
    lo = l.shift(1).rolling(POS_WIN, min_periods=60).min().iloc[-1]
    hi = h.shift(1).rolling(POS_WIN, min_periods=60).max().iloc[-1]
    ppos = (c.iloc[-1] - lo) / (hi - lo) if hi > lo else 0.5
    vr = v.iloc[-1] / v.shift(1).rolling(20, min_periods=10).mean().iloc[-1]
    vr_pct = (v / v.shift(1).rolling(20, min_periods=10).mean()).rolling(
        VOL_PCT_WIN, min_periods=120
    ).rank(pct=True).iloc[-1]
    ok = ppos >= PRICE_MIN and vr_pct >= VOL_PCT_MIN
    return {
        "state": "TRIGGERED" if ok else "QUIET",
        "price_pos": round(float(ppos) * 100, 1),
        "vol_ratio": round(float(vr), 2),
        "vol_pct": round(float(vr_pct) * 100, 1),
        "close": round(float(c.iloc[-1]), 2),
    }


def render_markdown(results: dict, date_str: str) -> str:
    lines = [
        f"# 动量启动状态哨（{date_str}）",
        "",
        f"> {RULE_TEXT}",
        "",
        "| 指数 | 状态 | 价格位置% | 量比 | 量比历史分位% | 收盘 | ETF |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, (st, etf) in results.items():
        if st.get("note"):
            lines.append(f"| {name} | QUIET | — | — | — | — | {etf} |")
            continue
        lines.append(
            f"| {name} | {st['state']} | {st['price_pos']} | {st['vol_ratio']} | "
            f"{st['vol_pct']} | {st['close']} | {etf} |"
        )
    lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="动量启动状态哨")
    parser.add_argument("--output-dir", default=str(_REPO_ROOT / "reports"))
    parser.add_argument("--bars-dir", default=str(_REPO_ROOT / "data" / "ashare" / "index_bars"))
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    results: dict = {}
    for sym, name, etf in INDICES:
        p = Path(args.bars_dir) / f"{sym}.csv"
        if not p.exists():
            continue
        df = pd.read_csv(p, parse_dates=["date"])
        results[name] = (evaluate(df), etf)

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(results, date_str)
    (out_dir / f"ashare_momentum_state_{date_str}.md").write_text(md, encoding="utf-8")
    (out_dir / f"ashare_momentum_state_{date_str}.json").write_text(
        json.dumps(
            {"date": date_str, "indices": {k: {"state": v[0], "etf": v[1]} for k, v in results.items()}},
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
