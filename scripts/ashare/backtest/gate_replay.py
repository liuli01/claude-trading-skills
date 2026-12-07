"""市场闸门逐日回放：对每个交易日用"截至当日"的指数切片合成闸门等级。

忠实性原则：直接调用实盘 gate_combiner.evaluate_index + build_gate，
传入 date <= day 的切片，无前视偏差。指数日线读本地 index_bars_full/，
amount 列映射为闸门所需的 volume（与 data_loader 腾讯源口径一致）。

用法：
    python3 scripts/ashare/backtest/gate_replay.py \
        --out data/ashare/backtest/gate_daily.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
INDEX_DIR = REPO_ROOT / "data" / "ashare" / "index_bars_full"
DEFAULT_OUT = REPO_ROOT / "data" / "ashare" / "backtest" / "gate_daily.csv"

sys.path.insert(0, str(REPO_ROOT / "skills" / "ashare-market-gate" / "scripts"))
import gate_combiner as gc  # noqa: E402
from models import INDICES  # noqa: E402

_CAP = {"NORMAL": 100, "CAUTION": 60, "HIGH": 30, "SEVERE": 0}


def load_index_bars(index_dir: Path = INDEX_DIR) -> dict[str, pd.DataFrame]:
    """读三指数本地日线，amount → volume，date 归一化升序。"""
    bars: dict[str, pd.DataFrame] = {}
    for cfg in INDICES:
        path = index_dir / f"{cfg.symbol}.csv"
        if not path.exists():
            continue
        df = pd.read_csv(path)
        if "volume" not in df.columns and "amount" in df.columns:
            df = df.rename(columns={"amount": "volume"})
        df["date"] = pd.to_datetime(df["date"]).dt.normalize()
        bars[cfg.symbol] = df.sort_values("date").reset_index(drop=True)
    return bars


def gate_for_day(day: pd.Timestamp, bars_map: dict[str, pd.DataFrame]) -> dict:
    """合成单日闸门：每个指数用 date <= day 的切片评估，再合成总等级。"""
    results = []
    for cfg in INDICES:
        df = bars_map.get(cfg.symbol)
        if df is None:
            continue
        sl = df[df["date"] <= day]
        if sl.empty:
            continue
        results.append(gc.evaluate_index(cfg, sl))
    if not results:
        return {"date": str(day.date()), "level": "SEVERE", "cap": 0}
    gate = gc.build_gate(results, str(day.date()))
    return {"date": str(day.date()), "level": gate.level, "cap": _CAP[gate.level]}


def replay_gates(days: pd.DatetimeIndex, bars_map: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """逐日回放闸门，返回 DataFrame(date, level, cap)。"""
    rows = [gate_for_day(day, bars_map) for day in days]
    return pd.DataFrame(rows)


def ashare_trading_days(bars_map: dict[str, pd.DataFrame]) -> pd.DatetimeIndex:
    """三指数日期并集（A 股交易日历近似）。"""
    dates = pd.concat([df["date"] for df in bars_map.values()]).drop_duplicates().sort_values()
    return pd.DatetimeIndex(dates.dt.normalize().unique())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="市场闸门逐日回放")
    parser.add_argument("--index-dir", type=Path, default=INDEX_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    bars_map = load_index_bars(args.index_dir)
    if len(bars_map) < 3:
        print(f"错误: 指数数据不足（{len(bars_map)}/3），需 sh000001/sz399006/sh000688", file=sys.stderr)
        return 1
    days = ashare_trading_days(bars_map)
    df = replay_gates(days, bars_map)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"回放 {len(df)} 个交易日 → {args.out}")
    print(df["level"].value_counts().to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
