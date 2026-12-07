"""逐日回放外盘信号：对每个 A 股交易日合成当日外盘状态（无前视偏差）。

对齐规则（以实盘 15:10 收盘链路视角）：
- 美股隔夜：取美股交易日期 < t 的最后两根收盘。美股 t-1 日 16:00 ET 收盘 =
  北京 t 日凌晨，当日 15:10 时可用；t 日当晚美股尚未开盘，不可使用。
- 亚太：取同日（date == t）收盘，prev 取该指数在 t 之前的最后一根。
  日经 13:00 / 台湾 13:30 / 首尔 14:30 CST 收盘，均早于 A股 15:10。
- 若某亚太指数 t 日无数据（休市），跳过该指数（等同实盘 _load_live 的缺失处理）。

合成调用实盘同款 global_math.us_overnight / asia_morning / synthesize。

用法：
    python3 scripts/ashare/backtest/global_replay.py
    python3 scripts/ashare/backtest/global_replay.py --out data/ashare/backtest/global_signal_daily.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[3] / "skills" / "ashare-global-signal" / "scripts"),
)
import global_math as gm  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
GLOBAL_DIR = REPO_ROOT / "data" / "ashare" / "backtest" / "global_bars"
BARS_DIR = REPO_ROOT / "data" / "ashare" / "backtest" / "hs300" / "bars"
DEFAULT_OUT = REPO_ROOT / "data" / "ashare" / "backtest" / "global_signal_daily.csv"

# file → (显示名, global_math 期望的 symbol 键)
US_META = {
    "DJI": ("道指", ".DJI"),
    "SPX": ("标普500", ".INX"),
    "IXIC": ("纳指", ".IXIC"),
}
ASIA_META = {
    "NKY": ("日经225", "日经225指数"),
    "KOSPI": ("首尔综合", "首尔综合指数"),
    "TWJQ": ("台湾加权", "中国台湾加权指数"),
}


def load_global_bars(global_dir: Path = GLOBAL_DIR) -> dict[str, pd.DataFrame]:
    """读外盘日线缓存 → {file: DataFrame(date, close, ...)}，按日期排序。"""
    out: dict[str, pd.DataFrame] = {}
    for file in list(US_META) + list(ASIA_META):
        path = global_dir / f"{file}.csv"
        if not path.exists():
            continue
        df = pd.read_csv(path)
        df["date"] = pd.to_datetime(df["date"]).dt.normalize()
        out[file] = df.sort_values("date").reset_index(drop=True)
    return out


def ashare_trading_days(bars_dir: Path = BARS_DIR) -> pd.DatetimeIndex:
    """回测股票池 bars 的日期并集（即 A 股交易日历）。"""
    dates = []
    for p in bars_dir.glob("*.csv"):
        d = pd.read_csv(p, usecols=["date"])
        dates.append(pd.to_datetime(d["date"]))
    all_dates = pd.concat(dates).drop_duplicates().sort_values()
    return pd.DatetimeIndex(all_dates.dt.normalize().unique())


def us_rows_for(day: pd.Timestamp, bars: dict[str, pd.DataFrame]) -> list[dict]:
    """当日可用的美股隔夜涨跌（无前视：只用 date < day 的收盘）。"""
    rows = []
    for file, (name, key) in US_META.items():
        df = bars.get(file)
        if df is None:
            continue
        hist = df[df["date"] < day]
        if len(hist) < 2:
            continue
        prev, last = hist["close"].iloc[-2], hist["close"].iloc[-1]
        rows.append({"symbol": key, "name": name, "pct": gm.pct_change(prev, last)})
    return rows


def asia_rows_for(day: pd.Timestamp, bars: dict[str, pd.DataFrame]) -> list[dict]:
    """当日亚太指数涨跌（同日收盘；当日无数据的指数跳过）。"""
    rows = []
    for file, (name, key) in ASIA_META.items():
        df = bars.get(file)
        if df is None:
            continue
        today = df[df["date"] == day]
        hist = df[df["date"] < day]
        if today.empty or hist.empty:
            continue
        prev, last = hist["close"].iloc[-1], today["close"].iloc[-1]
        rows.append({"symbol": key, "name": name, "pct": gm.pct_change(prev, last)})
    return rows


def replay_global_signals(days: pd.DatetimeIndex, bars: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """对每个 A 股交易日合成 us/asia/syn 三档外盘信号。"""
    records = []
    for day in days:
        us_rows = us_rows_for(day, bars)
        asia_rows = asia_rows_for(day, bars)
        us_sig = gm.us_overnight(us_rows) if us_rows else {"signal": "NEUTRAL", "worst": None}
        asia_sig = gm.asia_morning(asia_rows) if asia_rows else {"signal": "NEUTRAL", "worst": None}
        syn = gm.synthesize(us_sig, asia_sig)
        rec = {
            "date": day,
            "us_signal": us_sig["signal"],
            "asia_signal": asia_sig["signal"],
            "syn_signal": syn["signal"],
        }
        for r in us_rows:
            rec[f"us_{r['name']}_pct"] = r["pct"]
        for r in asia_rows:
            rec[f"asia_{r['name']}_pct"] = r["pct"]
        records.append(rec)
    return pd.DataFrame(records)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="逐日回放外盘信号（无前视偏差）")
    parser.add_argument("--global-dir", type=Path, default=GLOBAL_DIR, help="外盘日线缓存目录")
    parser.add_argument("--bars-dir", type=Path, default=BARS_DIR, help="A股股票池日线目录")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="输出 CSV 路径")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    bars = load_global_bars(args.global_dir)
    missing = [f for f in list(US_META) + list(ASIA_META) if f not in bars]
    if len(bars) < 4:
        print(
            f"错误: 外盘数据不足（缺 {'/'.join(missing)}），请先运行 fetch_global.py",
            file=sys.stderr,
        )
        return 1
    if missing:
        print(f"警告: 缺少外盘数据 {'/'.join(missing)}", file=sys.stderr)

    days = ashare_trading_days(args.bars_dir)
    df = replay_global_signals(days, bars)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"回放 {len(df)} 个交易日 → {args.out}")
    print(df["syn_signal"].value_counts().to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
