"""低开放量观察哨：上证/深证 低开>0.5% + 距30日低>20% + 放量≥1.2
→ 尾盘买（收盘价），次日盘中 +1%~+2% 限价卖出。

回测（2026-12-15，全历史）：
- 上证 N30位高+放量组：次日盘中高点>今收概率 96%、高点均值 +2.54%
- 深证：98%、+2.41%
- 创业板同形态次日收盘均值为负 —— 本项目不适用创业板，仅做上证/深证。

两种模式：
- close（15:35 收盘链路）：用当日真实量能判定，TRIGGERED 即"尾盘可买"
- preview（09:26 盘前）：用竞价缺口 + 昨日量能阶段预判，PREVIEW 表示
  "若收盘仍满足条件，今天尾盘可买"（当日量能待收盘确认）

用法：
    python3 scripts/ashare/gapdown_fade_watch.py --mode close --output-dir reports/
    python3 scripts/ashare/gapdown_fade_watch.py --mode preview --output-dir reports/
输出：reports/ashare_gapdown_watch_YYYYMMDD.{md,json}；恒退出 0。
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

INDICES = [
    ("sh000001", "上证指数", -0.5),
    ("sz399001", "深证成指", -0.5),
]
POS_MIN_PCT = 20.0   # 距30日低点 > 20%
VOL_MIN = 1.2        # 量比 ≥ 1.2
WIN_POS = 30         # 位置窗口
VOL_WIN = 30         # 量能窗口

RULE_TEXT = (
    "规则（全历史验证）：上证/深证低开>0.5% + 距30日低>20% + 量比≥1.2 → 尾盘买；"
    "次日盘中挂 +1%~+2% 限价卖出（历史触及概率96~98%、高点均值+2.2~2.5%）。"
    "创业板同形态次日收盘均值为负，不适用。观察哨仅提示，不构成交易建议。"
)


def _norm(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "amount" not in df.columns and "volume" in df.columns:
        df = df.rename(columns={"volume": "amount"})
    return df.sort_values("date").reset_index(drop=True)


def evaluate(df: pd.DataFrame, gap_th: float, today_gap: float | None = None) -> dict:
    """close 模式 today_gap=None（用末根K线）；preview 模式传入竞价缺口。"""
    df = _norm(df)
    closes, lows = df["close"].astype(float), df["low"].astype(float)
    vols = df["amount"].astype(float)
    if today_gap is None:
        if len(df) < 62:
            return {"state": "QUIET", "note": "数据不足"}
        prev_close = closes.iloc[-2]
        gap = (df["open"].astype(float).iloc[-1] / prev_close - 1) * 100
        prior_low = lows.iloc[-31:-1].min()
        dist30 = (prev_close / prior_low - 1) * 100 if prior_low > 0 else None
        vol_ratio = vols.iloc[-1] / vols.iloc[-31:-1].mean() if vols.iloc[-31:-1].mean() else None
        state_ok = "TRIGGERED"
    else:
        if len(df) < 61:
            return {"state": "QUIET", "note": "数据不足"}
        prev_close = closes.iloc[-1]
        gap = today_gap
        prior_low = lows.iloc[-30:].min()
        dist30 = (prev_close / prior_low - 1) * 100 if prior_low > 0 else None
        vol_ratio = vols.iloc[-1] / vols.iloc[-31:-1].mean() if vols.iloc[-31:-1].mean() else None
        state_ok = "PREVIEW"
    conditions = (
        gap is not None
        and gap <= gap_th
        and dist30 is not None
        and dist30 > POS_MIN_PCT
        and vol_ratio is not None
        and vol_ratio >= VOL_MIN
    )
    close_now = float(closes.iloc[-1]) if today_gap is None else float(closes.iloc[-1])
    return {
        "state": state_ok if conditions else "QUIET",
        "gap": round(gap, 2),
        "dist30": round(dist30, 2) if dist30 is not None else None,
        "vol_ratio": round(vol_ratio, 2) if vol_ratio is not None else None,
        "ref_close": round(close_now, 2),
        "t1_target": round(close_now * 1.01, 2),
        "t2_target": round(close_now * 1.02, 2),
    }


def fetch_gaps(symbols: list[str]) -> dict[str, float]:
    url = "https://qt.gtimg.cn/q=" + ",".join(symbols)
    raw = urllib.request.urlopen(url, timeout=15).read().decode("gbk", "replace")
    out: dict[str, float] = {}
    for line in raw.strip().split(";"):
        if "~" not in line:
            continue
        try:
            sym = line.split("=")[0].split("_")[-1].strip()
            f = line.split("~")
            prev, opn = float(f[4]), float(f[5])
            if prev > 0 and opn > 0:
                out[sym] = round((opn / prev - 1) * 100, 2)
        except (ValueError, IndexError):
            continue
    return out


def render_markdown(results: dict[str, dict], mode: str, date_str: str) -> str:
    lines = [
        f"# 低开放量观察哨（{date_str}，{'收盘判定' if mode == 'close' else '盘前预判'}）",
        "",
        f"> {RULE_TEXT}",
        "",
        "| 指数 | 状态 | 缺口 | 距30日低 | 量比 | 昨收 | +1%卖单 | +2%卖单 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, st in results.items():
        if st.get("note"):
            lines.append(f"| {name} | QUIET | — | — | — | — | — | — |")
            continue
        lines.append(
            f"| {name} | {st['state']} | {st['gap']:+.2f}% | {st['dist30']:+.1f}% | "
            f"{st['vol_ratio']:.2f} | {st['ref_close']} | {st['t1_target']} | {st['t2_target']} |"
        )
    lines.append("")
    if mode == "preview" and any(s["state"] == "PREVIEW" for s in results.values()):
        lines += ["> PREVIEW：今晨缺口中条件成立——**若收盘时量能仍≥1.2，则今天尾盘可买**，明早挂上表 +1%/+2% 卖单。", ""]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="低开放量观察哨")
    parser.add_argument("--mode", choices=["close", "preview"], default="close")
    parser.add_argument("--output-dir", default=str(_REPO_ROOT / "reports"))
    parser.add_argument("--bars-dir", default=str(_REPO_ROOT / "data" / "ashare" / "index_bars"))
    parser.add_argument("--today-gaps", nargs="*", help="symbol:gap，如 sh000001:-0.5")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    gaps: dict[str, float] = {}
    if args.mode == "preview":
        for it in args.today_gaps or []:
            try:
                k, v = it.split(":")
                gaps[k] = float(v)
            except ValueError:
                continue
        if not gaps:
            try:
                gaps = fetch_gaps([s for s, _, _ in INDICES])
            except Exception as exc:  # noqa: BLE001
                print(f"警告: 缺口获取失败（{str(exc)[:50]}）", file=sys.stderr)

    results: dict[str, dict] = {}
    for sym, name, th in INDICES:
        p = Path(args.bars_dir) / f"{sym}.csv"
        if not p.exists():
            print(f"警告: 缺 {p}，跳过 {name}", file=sys.stderr)
            continue
        df = pd.read_csv(p, parse_dates=["date"])
        tg = gaps.get(sym) if args.mode == "preview" else None
        if args.mode == "preview" and tg is None:
            results[name] = {"state": "QUIET", "note": "缺口缺失"}
            continue
        results[name] = evaluate(df, th, today_gap=tg)

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(results, args.mode, date_str)
    (out_dir / f"ashare_gapdown_watch_{date_str}.md").write_text(md, encoding="utf-8")
    (out_dir / f"ashare_gapdown_watch_{date_str}.json").write_text(
        json.dumps({"date": date_str, "mode": args.mode, "indices": results}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_gapdown_watch_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
