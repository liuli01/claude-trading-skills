"""闸门阈值历史校准：风险分级与 FTD 阈值的前瞻收益统计。

用法：
    python3 scripts/ashare/calibrate_thresholds.py \
        --history-dir data/ashare/index_bars_full --output-dir reports/

输入 CSV 需含 date/open/close/high/low 与 volume（或 amount，按量代理）。
输出 reports/ashare_threshold_calibration_YYYYMMDD.{md,json}。

这是研究工具：统计为描述性（重叠窗口、非独立样本），不构成交易建议。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_HISTORY_DIR = REPO_ROOT / "data" / "ashare" / "index_bars_full"

MIN_DECLINE_PCT = 0.2  # 派发日：收盘跌幅阈值
CAUTION_D25, HIGH_D25, HIGH_D15, HIGH_D5 = 3, 5, 3, 2
SEVERE_D25, SEVERE_D15, SEVERE_MA_D25 = 6, 4, 5
LEVELS = ("NORMAL", "CAUTION", "HIGH", "SEVERE")


def _norm_bars(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["date"] = pd.to_datetime(out["date"])
    if "volume" not in out.columns:
        out["volume"] = out["amount"] if "amount" in out.columns else 1.0
    return out.sort_values("date").reset_index(drop=True)


def forward_return(closes, idx: int, horizon: int) -> float | None:
    if idx is None or idx < 0 or idx + horizon >= len(closes):
        return None
    start, end = float(closes[idx]), float(closes[idx + horizon])
    if start <= 0:
        return None
    return round((end / start - 1) * 100, 2)


def distribution_day_flags(bars: pd.DataFrame, decline_pct: float = MIN_DECLINE_PCT) -> list[bool]:
    """逐日派发目标记：收盘跌幅 ≥decline_pct 且成交量高于前一日。"""
    closes = bars["close"].to_numpy(float)
    vols = bars["volume"].to_numpy(float)
    flags = [False] * len(closes)
    for i in range(1, len(closes)):
        chg = closes[i] / closes[i - 1] - 1 if closes[i - 1] > 0 else 0.0
        if chg * 100 <= -decline_pct and vols[i] > vols[i - 1]:
            flags[i] = True
    return flags


def _count(flags: list[bool], end: int, window: int) -> int:
    start = max(0, end - window + 1)
    return sum(flags[start : end + 1])


def classify(d5: int, d15: int, d25: int, below_ma50: bool) -> str:
    if d25 >= SEVERE_D25 or d15 >= SEVERE_D15:
        return "SEVERE"
    if below_ma50 and d25 >= SEVERE_MA_D25:
        return "SEVERE"
    if d25 >= HIGH_D25 or d15 >= HIGH_D15 or d5 >= HIGH_D5:
        return "HIGH"
    if d25 >= CAUTION_D25:
        return "CAUTION"
    return "NORMAL"


def risk_level_series(bars: pd.DataFrame, decline_pct: float = MIN_DECLINE_PCT) -> list[dict]:
    """逐日风险等级（需至少 50 根用于 MA50）。"""
    df = _norm_bars(bars)
    closes = df["close"].to_numpy(float)
    flags = distribution_day_flags(df, decline_pct)
    ma50 = df["close"].rolling(50).mean().to_numpy(float)
    out: list[dict] = []
    for i in range(50, len(df)):
        d5, d15, d25 = _count(flags, i, 5), _count(flags, i, 15), _count(flags, i, 25)
        below = bool(closes[i] < ma50[i]) if ma50[i] == ma50[i] else False
        out.append(
            {
                "idx": i,
                "date": str(df["date"].iloc[i].date()),
                "d5": d5,
                "d15": d15,
                "d25": d25,
                "below_ma50": below,
                "level": classify(d5, d15, d25, below),
            }
        )
    return out


def ftd_event_indices(
    bars: pd.DataFrame,
    gain_pct: float,
    decline_pct: float = 3.0,
    lookback: int = 20,
    dedupe: int = 10,
) -> list[int]:
    """近似 FTD：回撤 ≥decline_pct 见底后，反弹第 4–10 天出现
    涨幅 ≥gain_pct 且放量的日子，记为该阈值的确认日。"""
    df = _norm_bars(bars)
    closes = df["close"].to_numpy(float)
    vols = df["volume"].to_numpy(float)
    events: list[int] = []
    last = -(10**9)
    n = len(closes)
    for i in range(lookback, n - 11):
        peak = max(closes[i - lookback : i])
        if closes[i] > peak * (1 - decline_pct / 100):
            continue
        if closes[i + 1] <= closes[i]:
            continue
        day1 = i + 1
        for d in range(day1 + 3, min(day1 + 10, n - 1)):
            gain = (closes[d] / closes[d - 1] - 1) * 100 if closes[d - 1] > 0 else 0
            if gain >= gain_pct and vols[d] > vols[d - 1]:
                if d - last >= dedupe:
                    events.append(d)
                    last = d
                break
    return events


def _stats(returns: list[float]) -> dict:
    vals = [r for r in returns if r is not None]
    if not vals:
        return {"count": 0, "mean_fwd": None, "median_fwd": None, "win_rate": None}
    arr = pd.Series(vals)
    return {
        "count": len(vals),
        "mean_fwd": round(float(arr.mean()), 2),
        "median_fwd": round(float(arr.median()), 2),
        "win_rate": round(float((arr > 0).mean()) * 100, 1),
    }


def calibrate_risk_levels(bars: pd.DataFrame, horizons: tuple[int, ...] = (5, 10, 20)) -> dict:
    df = _norm_bars(bars)
    closes = df["close"].to_numpy(float)
    series = risk_level_series(df)
    result: dict[str, dict] = {lv: {f"fwd{h}": [] for h in horizons} for lv in LEVELS}
    for row in series:
        for h in horizons:
            fr = forward_return(closes, row["idx"], h)
            if fr is not None:
                result[row["level"]][f"fwd{h}"].append(fr)
    out: dict[str, dict] = {}
    for lv, buckets in result.items():
        if not buckets["fwd5"]:
            continue
        out[lv] = {"days": len(buckets["fwd5"])}
        for h in horizons:
            stats = _stats(buckets[f"fwd{h}"])
            out[lv][f"mean_fwd{h}"] = stats["mean_fwd"]
            out[lv][f"median_fwd{h}"] = stats["median_fwd"]
            out[lv][f"win_rate{h}"] = stats["win_rate"]
    return out


def calibrate_ftd_thresholds(
    bars: pd.DataFrame, thresholds: tuple[float, ...] = (0.8, 1.0, 1.5, 2.0, 2.5), horizon: int = 20
) -> dict[str, dict]:
    df = _norm_bars(bars)
    closes = df["close"].to_numpy(float)
    out: dict[str, dict] = {}
    for th in thresholds:
        events = ftd_event_indices(df, gain_pct=th)
        returns = [forward_return(closes, e, horizon) for e in events]
        stats = _stats(returns)
        out[str(th)] = {
            "count": stats["count"],
            "mean_fwd": stats["mean_fwd"],
            "median_fwd": stats["median_fwd"],
            "win_rate": stats["win_rate"],
            "horizon": horizon,
        }
    return out


def dd_sensitivity(
    bars: pd.DataFrame, thresholds: tuple[float, ...] = (0.2, 0.3, 0.5, 0.8), horizon: int = 20
) -> dict[str, dict]:
    """派发日跌幅阈值敏感性：各阈值下 SEVERE 占比与其前瞻收益。"""
    df = _norm_bars(bars)
    closes = df["close"].to_numpy(float)
    out: dict[str, dict] = {}
    for th in thresholds:
        series = risk_level_series(df, decline_pct=th)
        total = len(series) or 1
        severe = [r for r in series if r["level"] == "SEVERE"]
        normal = [r for r in series if r["level"] == "NORMAL"]
        s_stats = _stats([forward_return(closes, r["idx"], horizon) for r in severe])
        n_stats = _stats([forward_return(closes, r["idx"], horizon) for r in normal])
        out[str(th)] = {
            "severe_share_pct": round(len(severe) / total * 100, 1),
            "severe_mean_fwd": s_stats["mean_fwd"],
            "severe_win_rate": s_stats["win_rate"],
            "normal_mean_fwd": n_stats["mean_fwd"],
            "normal_win_rate": n_stats["win_rate"],
        }
    return out


def render_markdown(results: dict, date_str: str) -> str:
    lines = [
        f"# A股闸门阈值历史校准（{date_str}）",
        "",
        "> 研究工具：重叠窗口、非独立样本，仅作描述性统计，不构成交易建议。"
        "派发日口径：收盘跌幅 ≥0.2% 且量增；风险等级沿用闸门阈值。",
        "",
    ]
    for symbol, data in results.items():
        lines += [
            f"## {symbol}（{data['bars']} 根，{data['start']} → {data['end']}）",
            "",
            "### 风险等级 → 指数前瞻收益",
            "",
            "| 等级 | 天数 | 5日均值% | 10日均值% | 20日均值% | 20日胜率% |",
            "|---|---|---|---|---|---|",
        ]
        for lv in LEVELS:
            row = data["risk_levels"].get(lv)
            if not row:
                continue
            lines.append(
                f"| {lv} | {row['days']} | {row.get('mean_fwd5')} "
                f"| {row.get('mean_fwd10')} | {row.get('mean_fwd20')} "
                f"| {row.get('win_rate20')} |"
            )
        lines += [
            "",
            "### 派发日跌幅阈值敏感性",
            "",
            "| 跌幅阈值% | SEVERE 占比 | SEVERE 20日均值% | SEVERE 胜率% "
            "| NORMAL 20日均值% | NORMAL 胜率% |",
            "|---|---|---|---|---|---|",
        ]
        for th, row in data.get("dd_sensitivity", {}).items():
            lines.append(
                f"| {th} | {row['severe_share_pct']} | {row['severe_mean_fwd']} "
                f"| {row['severe_win_rate']} | {row['normal_mean_fwd']} "
                f"| {row['normal_win_rate']} |"
            )
        lines += [
            "",
            "### FTD 阈值敏感性（确认后 20 日前瞻收益）",
            "",
            "| 阈值% | 确认次数 | 20日均值% | 20日中位% | 20日胜率% |",
            "|---|---|---|---|---|",
        ]
        for th, row in data["ftd"].items():
            lines.append(
                f"| {th} | {row['count']} | {row['mean_fwd']} "
                f"| {row['median_fwd']} | {row['win_rate']} |"
            )
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="闸门阈值历史校准（风险等级 + FTD 阈值）")
    parser.add_argument("--history-dir", default=str(DEFAULT_HISTORY_DIR))
    parser.add_argument("--symbols", nargs="*", default=["sh000001", "sz399006", "sh000688"])
    parser.add_argument("--output-dir", default="reports")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    results: dict[str, dict] = {}
    for sym in args.symbols:
        path = Path(args.history_dir) / f"{sym}.csv"
        if not path.exists():
            print(f"警告: 缺少 {path}，跳过", file=sys.stderr)
            continue
        df = pd.read_csv(path)
        if len(df) < 120:
            print(f"警告: {sym} 历史不足 120 根，跳过", file=sys.stderr)
            continue
        results[sym] = {
            "bars": len(df),
            "start": str(pd.to_datetime(df["date"]).min().date()),
            "end": str(pd.to_datetime(df["date"]).max().date()),
            "risk_levels": calibrate_risk_levels(df),
            "dd_sensitivity": dd_sensitivity(df),
            "ftd": calibrate_ftd_thresholds(df),
        }
    if not results:
        print("错误: 没有可用的指数历史数据", file=sys.stderr)
        return 1

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(results, date_str)
    (out_dir / f"ashare_threshold_calibration_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {"date": date_str, "results": results}
    (out_dir / f"ashare_threshold_calibration_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_threshold_calibration_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
