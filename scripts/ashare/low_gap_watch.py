"""低位低开修复观察哨（只记录，不推荐交易）。

条件：前一交易日收盘距 120 日低点 ≤10%（低位）+ 今日低开 ≥0.5%。
记录：当日「修复幅度」= 收盘 vs 开盘。目的：用前瞻样本回答
「低位低开→日内修复」是否真为正期望（历史统计≈五五开、均值微负）。

累计样本存 data/ashare/low_gap_samples.csv（同日同指数去重）。
满 30 个样本后按胜率/均值下结论：≥55% 且均值>+0.2% → 可升级正式规则。

用法：python3 scripts/ashare/low_gap_watch.py --output-dir reports/
输出：reports/ashare_low_gap_watch_YYYYMMDD.{md,json}；恒退出 0。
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
    ("sh000001", "上证指数"),
    ("sz399001", "深证成指"),
    ("sz399006", "创业板指"),
    ("sh000688", "科创50"),
]
GAP_TH = -0.5      # 低开 ≥0.5%
POS_MAX = 10.0     # 距120日低 ≤10%
TARGET_N = 30      # 目标样本数


def evaluate(df: pd.DataFrame, gap_th: float = GAP_TH, pos_max: float = POS_MAX) -> dict:
    df = df.sort_values("date").reset_index(drop=True)
    if len(df) < 125:
        return {"state": "QUIET", "note": "数据不足"}
    o, l, c = df["open"].astype(float), df["low"].astype(float), df["close"].astype(float)
    prev_close = float(c.iloc[-2])
    gap = (o.iloc[-1] / prev_close - 1) * 100
    prior_low = float(l.iloc[-121:-1].min())
    dist120 = (prev_close / prior_low - 1) * 100 if prior_low > 0 else None
    repaired = (c.iloc[-1] / o.iloc[-1] - 1) * 100
    day = (c.iloc[-1] / prev_close - 1) * 100
    ok = gap <= gap_th and dist120 is not None and dist120 <= pos_max
    return {
        "state": "SAMPLE" if ok else "QUIET",
        "gap": round(gap, 2),
        "dist120": round(dist120, 2) if dist120 is not None else None,
        "repaired_pct": round(repaired, 2),
        "day_pct": round(day, 2),
    }


def append_samples(samples_dir: Path, rows: list[dict]) -> Path:
    samples_dir.mkdir(parents=True, exist_ok=True)
    path = samples_dir / "low_gap_samples.csv"
    df = pd.read_csv(path) if path.exists() else pd.DataFrame(
        columns=["date", "index", "gap", "dist120", "repaired_pct", "day_pct"]
    )
    if rows:
        df = pd.concat([df, pd.DataFrame(rows)], ignore_index=True)
        df = df.drop_duplicates(subset=["date", "index"], keep="last")
    df.to_csv(path, index=False, encoding="utf-8-sig")  # 空样本也建文件，避免读取失败
    return path


def summarize_samples(df: pd.DataFrame) -> dict:
    r = df["repaired_pct"].astype(float)
    n = len(r)
    if n == 0:
        return {"n": 0, "win_rate": None, "mean": None, "t": None}
    t = r.mean() / (r.std(ddof=1) / n**0.5) if n > 1 and r.std(ddof=1) > 0 else 0
    return {
        "n": n,
        "win_rate": round(float((r > 0).mean()), 3),
        "mean": round(float(r.mean()), 2),
        "t": round(float(t), 2),
    }


def render_markdown(today: dict, cum: dict, date_str: str) -> str:
    lines = [
        f"# 低位低开修复观察哨（{date_str}）",
        "",
        "> 规则（观察级，不推荐交易）：前一交易日距120日低≤10% + 今日低开≥0.5% → "
        "记录当日收盘vs开盘的修复幅度。历来统计≈五五开、均值微负；本哨用前瞻样本验证。",
        "",
        "## 今日",
        "",
        "| 指数 | 状态 | 缺口 | 距120日低 | 修复%（收vs开） | 全日% |",
        "|---|---|---|---|---|---|",
    ]
    for name, st in today.items():
        if st.get("note"):
            lines.append(f"| {name} | QUIET | — | — | — | — |")
            continue
        lines.append(
            f"| {name} | {st['state']} | {st['gap']:+.2f}% | {st['dist120']:+.1f}% | "
            f"{st['repaired_pct']:+.2f}% | {st['day_pct']:+.2f}% |"
        )
    lines += ["", "## 累计样本", ""]
    if cum.get("n"):
        lines.append(
            f"- 样本 {cum['n']}/{TARGET_N} | 修复胜率 {cum['win_rate']*100:.0f}% | "
            f"均值 {cum['mean']:+.2f}% | t={cum['t']}"
        )
        status = "✅ 可评估升级" if cum["n"] >= TARGET_N else "⏳ 样本不足"
        lines.append(f"- {status}")
    else:
        lines.append(f"- 尚无样本（目标 {TARGET_N} 笔）")
    lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="低位低开修复观察哨（只记录）")
    parser.add_argument("--output-dir", default=str(_REPO_ROOT / "reports"))
    parser.add_argument("--bars-dir", default=str(_REPO_ROOT / "data" / "ashare" / "index_bars"))
    parser.add_argument(
        "--samples-dir", default=str(_REPO_ROOT / "data" / "ashare"), help="样本CSV目录"
    )
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    today: dict[str, dict] = {}
    rows: list[dict] = []
    date_str = datetime.now().strftime("%Y%m%d")
    for sym, name in INDICES:
        p = Path(args.bars_dir) / f"{sym}.csv"
        if not p.exists():
            continue
        bars = pd.read_csv(p, parse_dates=["date"])
        st = evaluate(bars)
        today[name] = st
        if st["state"] == "SAMPLE":
            rows.append(
                {
                    "date": date_str,
                    "index": name,
                    "gap": st["gap"],
                    "dist120": st["dist120"],
                    "repaired_pct": st["repaired_pct"],
                    "day_pct": st["day_pct"],
                }
            )
    path = append_samples(Path(args.samples_dir), rows)
    df = pd.read_csv(path)
    cum = summarize_samples(df)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(today, cum, date_str)
    (out_dir / f"ashare_low_gap_watch_{date_str}.md").write_text(md, encoding="utf-8")
    (out_dir / f"ashare_low_gap_watch_{date_str}.json").write_text(
        json.dumps({"date": date_str, "today": today, "cumulative": cum}, ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_low_gap_watch_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
