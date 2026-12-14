"""当日收盘涨跌概率预测（开盘/午盘运行，条件频率法）。

输入：历史指数日线（截至昨日）+ 今日竞价缺口（开盘时）或午盘进度（可选）。
条件：缺口档 × 距30日低档（前收口径） 分层查表（样本<30 退化：缺口档→全样本）。
输出：今日收盘相对昨收的 7 档概率 + P(涨≥0.5/1/1.5/2%) / P(跌同档)。
午盘加参 --mid-ret（现价vs开盘%）--mid-vol（当前成交/昨日全天）：
输出「午盘进度评估」——历史 close-vs-open 分布中位数、当前所处位置、修复/回吐需求。

用法：
    python3 scripts/ashare/close_forecast.py --output-dir reports/ \
        --gaps sh000001:0.1 sz399006:0.7 sh000688:0.5
    python3 scripts/ashare/close_forecast.py --output-dir reports/ \
        --gaps sh000001:0.1 sz399006:0.7 --mid sh000001:-0.4 sz399006:-0.6
输出：reports/ashare_close_forecast_YYYYMMDD.{md,json}；恒退出 0。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

_REPO_ROOT = Path(__file__).resolve().parents[2]

BUCKETS = [
    (-np.inf, -2.0, "≤-2"),
    (-2.0, -1.5, "-2~-1.5"),
    (-1.5, -1.0, "-1.5~-1"),
    (-1.0, -0.5, "-1~-0.5"),
    (-0.5, 0.5, "±0.5"),
    (0.5, 1.0, "0.5~1"),
    (1.0, 1.5, "1~1.5"),
    (1.5, 2.0, "1.5~2"),
    (2.0, np.inf, "≥2"),
]
BUCKET_LABELS = [b[2] for b in BUCKETS]

GAP_RANGES = [
    (-np.inf, -1.5, "≤-1.5"),
    (-1.5, -1.0, "-1.5~-1"),
    (-1.0, -0.5, "-1~-0.5"),
    (-0.5, 0.5, "±0.5"),
    (0.5, 1.0, "0.5~1"),
    (1.0, 1.5, "1~1.5"),
    (1.5, np.inf, "≥1.5"),
]

INDICES = [("sh000001", "上证指数"), ("sz399006", "创业板指"), ("sh000688", "科创50"), ("sz399001", "深证成指")]
MIN_CELL = 30

def ensure_bars(path: Path, sym: str) -> pd.DataFrame:
    """读取日线；缺失或超过3天未更新时用腾讯源刷新（深证成指不在闸门刷新范围内）。"""
    need = not path.exists()
    if not need:
        try:
            last = pd.read_csv(path, usecols=["date"])["date"].iloc[-1]
            need = (pd.Timestamp.now().normalize() - pd.Timestamp(last)).days > 3
        except (ValueError, KeyError, OSError, IndexError):
            need = True
    if need:
        import akshare as ak

        df = ak.stock_zh_index_daily_tx(symbol=sym)
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(path, index=False)
    return pd.read_csv(path, parse_dates=["date"]).sort_values("date").reset_index(drop=True)




def gap_bucket(g: float) -> str:
    for lo, hi, lbl in GAP_RANGES:
        if (lo == -np.inf and g <= hi) or (lo < g <= hi):
            return lbl
    return "±0.5"


def _features(df: pd.DataFrame) -> pd.DataFrame:
    o, h, l, c = (df[k].astype(float) for k in ("open", "high", "low", "close"))
    v = df.get("amount", df.get("volume")).astype(float)
    pc = c.shift(1)
    feat = pd.DataFrame(
        {
            "gap": (o / pc - 1) * 100,
            "day": (c / pc - 1) * 100,       # 当日收盘 vs 昨收（目标）
            "cvo": (c / o - 1) * 100,        # 收盘 vs 开盘（午盘进度参照）
            "dlo30": (pc / l.shift(1).rolling(30).min() - 1) * 100,
        }
    )
    feat = feat.dropna(subset=["gap", "day", "cvo", "dlo30"])
    feat["gap_b"] = [gap_bucket(x) for x in feat["gap"]]
    feat["d30_b"] = np.where(feat.dlo30 > 15, ">15", np.where(feat.dlo30 > 5, "5~15", "≤5"))
    return feat


def _probs(series: pd.Series) -> dict:
    total = len(series)
    out = {}
    for lo, hi, lbl in BUCKETS:
        n = int(((series > lo) & (series <= hi)).sum())
        out[lbl] = round(n / total, 3)
    return out


def _tail_probs(series: pd.Series) -> dict:
    return {
        "p_up_05": round(float((series >= 0.5).mean()), 3),
        "p_up_1": round(float((series >= 1.0).mean()), 3),
        "p_up_15": round(float((series >= 1.5).mean()), 3),
        "p_up_2": round(float((series >= 2.0).mean()), 3),
        "p_down_05": round(float((series <= -0.5).mean()), 3),
        "p_down_1": round(float((series <= -1.0).mean()), 3),
        "p_down_15": round(float((series <= -1.5).mean()), 3),
        "p_down_2": round(float((series <= -2.0).mean()), 3),
    }


def forecast(bars: pd.DataFrame, gap: float) -> dict:
    feat = _features(bars)
    gb = gap_bucket(gap)
    # 今日的距30日低档：用昨日收盘（bars 末行）相对前30日低点
    c = bars["close"].astype(float)
    l = bars["low"].astype(float)
    prev_close = float(c.iloc[-1])
    lo30 = float(l.iloc[-30:].min())
    dist30 = (prev_close / lo30 - 1) * 100
    d30b = ">15" if dist30 > 15 else ("5~15" if dist30 > 5 else "≤5")

    base = _probs(feat["day"]) if len(feat) else {lbl: 0 for lbl in BUCKET_LABELS}
    cell = feat[(feat.gap_b == gb) & (feat.d30_b == d30b)]
    if len(cell) >= MIN_CELL:
        sample, fallback = cell["day"], "none"
        cell_label = f"{gb}×{d30b}"
    else:
        fallback_cell = feat[feat.gap_b == gb]
        if len(fallback_cell) >= MIN_CELL:
            sample, fallback = fallback_cell["day"], "gap"
            cell_label = f"{gb}（距30低档样本不足，退缺口档）"
        else:
            sample, fallback = feat["day"], "base"
            cell_label = "全样本基准"
    probs = _probs(sample)
    out = {
        "probs": probs,
        "cell": cell_label,
        "n": int(len(sample)),
        "fallback": fallback,
        "gap": round(gap, 2),
        "dist30": round(dist30, 2),
        "state": {"gap_bucket": gb, "dist30_bucket": d30b},
        **{lbl: base.get(lbl, 0) for lbl in BUCKET_LABELS},
    }
    out.update(_tail_probs(sample))
    # 供午盘参照：同 cell 的历史 close-vs-open
    out["_cvo_median"] = float(sample_med := feat[(feat.gap_b == gb)]["cvo"].median()) if len(feat) else 0.0
    return out


def midday_progress(bars: pd.DataFrame, gap: float, mid_ret: float, mid_vol: float | None) -> dict:
    feat = _features(bars)
    gb = gap_bucket(gap)
    sub = feat[feat.gap_b == gb]
    hist_median_open = float(sub["cvo"].median()) if len(sub) else 0.0
    hist_p_up_open = float((sub["cvo"] > 0).mean() * 100) if len(sub) else 50.0
    need_repair = round(hist_median_open - mid_ret, 2)
    return {
        "mid_ret": mid_ret,
        "mid_vol": mid_vol,
        "hist_median_open": round(hist_median_open, 2),
        "hist_p_close_above_open": round(hist_p_up_open, 0),
        "need_repair": need_repair,
        "n": int(len(sub)),
    }


def render_markdown(results: dict[str, dict], date_str: str) -> str:
    lines = [
        f"# 当日收盘概率预测（{date_str}）",
        "",
        "> 条件频率法：按开盘缺口档×距30日低档分层（样本<30退化），输出今日收盘"
        "相对昨收的 9 档概率。**走查回测：Brier 相对基准改善≈0（上证+0.8%/创业板0%/科创50-1.2%）"
        "——条件概率接近基准，仅作背景参考，不作交易依据；本页真正有价值的是「午盘进度」段"
        "（距历史 close-vs-open 中位还差多少）。**",
        "",
        "| 指数 | 缺口 | 概率档 | ≤-2 | -2~-1.5 | -1.5~-1 | -1~-0.5 | ±0.5 | 0.5~1 | 1~1.5 | 1.5~2 | ≥2 |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for name, r in results.items():
        probs = " | ".join(f"{r['probs'][lbl] * 100:.0f}%" for lbl in BUCKET_LABELS)
        lines.append(f"| {name} | {r['gap']:+.2f}% | {r['cell']}（n={r['n']}，截至{r.get('data_date','?')}） | {probs} |")
    lines += [
        "",
        "| 指数 | 涨≥0.5% | 涨≥1% | 涨≥1.5% | 涨≥2% | 跌≥0.5% | 跌≥1% | 跌≥1.5% | 跌≥2% |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name, r in results.items():
        lines.append(
            f"| {name} | {r['p_up_05'] * 100:.0f}% | {r['p_up_1'] * 100:.0f}% | {r['p_up_15'] * 100:.0f}% | "
            f"{r['p_up_2'] * 100:.0f}% | {r['p_down_05'] * 100:.0f}% | {r['p_down_1'] * 100:.0f}% | "
            f"{r['p_down_15'] * 100:.0f}% | {r['p_down_2'] * 100:.0f}% |"
        )
    lines.append("")
    mid_rows = [(name, r) for name, r in results.items() if r.get("midday")]
    if mid_rows:
        lines += ["## 午盘进度", ""]
        for name, r in mid_rows:
            m = r["midday"]
            lines.append(
                f"- **{name}**：现价vs开盘 {m['mid_ret']:+.2f}% | 同缺口档历史 close-vs-open 中位 "
                f"{m['hist_median_open']:+.2f}%（收盘高于开盘概率 {m['hist_p_close_above_open']:.0f}%，n={m['n']}）"
                f" → 距历史中位需修复/回吐 {m['need_repair']:+.2f}%"
            )
        lines.append("")
    return "\n".join(lines) + "\n"


def fetch_gaps(symbols: list[str]) -> dict[str, float]:
    """从腾讯实时行情取今开缺口（自动模式）。"""
    import urllib.request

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


def _parse_kv(items: list[str] | None) -> dict[str, float]:
    out = {}
    for it in items or []:
        try:
            k, v = it.split(":")
            out[k] = float(v)
        except ValueError:
            continue
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="当日收盘概率预测")
    parser.add_argument("--output-dir", default=str(_REPO_ROOT / "reports"))
    parser.add_argument("--bars-dir", default=str(_REPO_ROOT / "data" / "ashare" / "index_bars"))
    parser.add_argument("--gaps", nargs="*", help="symbol:gap_pct，如 sh000001:0.1")
    parser.add_argument("--mid", nargs="*", help="symbol:cur_vs_open_pct，如 sh000001:-0.4")
    parser.add_argument("--mid-vol", nargs="*", help="symbol:vol_ratio，如 sh000001:0.9")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    gaps = _parse_kv(args.gaps)
    if not gaps:
        try:
            gaps = fetch_gaps([sym for sym, _ in INDICES])
        except Exception as exc:  # noqa: BLE001
            print(f"警告: 自动取缺口失败（{str(exc)[:60]}）", file=sys.stderr)
    mids = _parse_kv(args.mid)
    midvols = _parse_kv(args.mid_vol)

    results: dict[str, dict] = {}
    for sym, name in INDICES:
        p = Path(args.bars_dir) / f"{sym}.csv"
        bars = ensure_bars(p, sym)
        gap = gaps.get(sym)
        if gap is None:
            print(f"警告: 未提供 {name} 缺口，跳过", file=sys.stderr)
            continue
        out = forecast(bars, gap)
        out["data_date"] = str(bars["date"].iloc[-1].date())
        if sym in mids:
            out["midday"] = midday_progress(bars, gap, mids[sym], midvols.get(sym))
        results[name] = out

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(results, date_str)
    (out_dir / f"ashare_close_forecast_{date_str}.md").write_text(md, encoding="utf-8")
    (out_dir / f"ashare_close_forecast_{date_str}.json").write_text(
        json.dumps({"date": date_str, "indices": results}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_close_forecast_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())