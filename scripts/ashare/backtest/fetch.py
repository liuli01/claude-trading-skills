"""沪深300 历史数据拉取与缓存（东财源，前复权 qfq）。

产出（与生产缓存 data/ashare/bars 隔离）：
    data/ashare/backtest/hs300/universe.csv     成分(code,name,symbol)
    data/ashare/backtest/hs300/bars/<code>.csv  个股日线（英文列，qfq）
    data/ashare/backtest/hs300/_benchmark.csv   sh000300 指数日线

断点续跑：个股缓存末根日期 ≥ 目标 end 即跳过；失败收集到 failed 列表。
联网失败属限流时经 proxy_pool 换代理重试一次。
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # scripts/ashare
import data_layer as dl  # noqa: E402  BAR_RENAME / BAR_COLUMNS_EN / symbol_of
from proxy_pool import env_proxy, get_proxy_pool, run_with_proxy_retry  # noqa: E402

import os

CACHE_DIR = Path(
    os.environ.get(
        "ASHARE_BT_DIR",
        str(Path(__file__).resolve().parents[3] / "data" / "ashare" / "backtest" / "hs300"),
    )
)
BARS_DIR = CACHE_DIR / "bars"
UNIVERSE_FILE = CACHE_DIR / "universe.csv"
BENCHMARK_FILE = CACHE_DIR / "_benchmark.csv"

BENCHMARK_SYMBOL = "sh000300"


def _ak():
    try:
        import akshare as ak
    except ImportError:
        print("错误: 缺少依赖 akshare。安装: pip install akshare", file=sys.stderr)
        sys.exit(2)
    return ak


def fetch_universe() -> pd.DataFrame:
    """沪深300 成分 -> code,name,symbol。"""
    ak = _ak()

    def call(proxy):
        def fetch():
            return ak.index_stock_cons_csindex(symbol="000300")

        if proxy:
            with env_proxy(proxy):
                return fetch()
        return fetch()

    df = run_with_proxy_retry(call, get_proxy_pool())
    df = df.rename(columns={"成分券代码": "code", "成分券名称": "name"})
    df["code"] = df["code"].astype(str).str.zfill(6)
    df = df[df["code"].map(dl.is_tradable_a_share)].reset_index(drop=True)
    df["symbol"] = df["code"].map(dl.symbol_of)
    return df[["code", "name", "symbol"]]


def _fetch_one_bars(code: str, start_date: str, end_date: str, source: str = "tx") -> pd.DataFrame:
    ak = _ak()

    def call(proxy):
        def fetch():
            if source == "tx":
                return ak.stock_zh_a_hist_tx(
                    symbol=dl.symbol_of(code),
                    start_date=start_date,
                    end_date=end_date,
                    adjust="qfq",
                )
            return ak.stock_zh_a_hist(
                symbol=code, period="daily", start_date=start_date, end_date=end_date, adjust="qfq"
            )

        if proxy:
            with env_proxy(proxy):
                return fetch()
        return fetch()

    df = run_with_proxy_retry(call, get_proxy_pool())
    if source == "tx":
        # 腾讯源：amount 实为成交量（手）；成交额/振幅/涨跌幅/换手率缺失补 NaN。
        df = df.rename(columns={"amount": "volume_lots"})
    else:
        df = df.rename(columns=dl.BAR_RENAME)
    df["date"] = pd.to_datetime(df["date"])
    for col in dl.BAR_COLUMNS_EN:
        if col not in df.columns:
            df[col] = float("nan")
    return df[dl.BAR_COLUMNS_EN]


def _last_date(path: Path) -> pd.Timestamp | None:
    if not path.exists():
        return None
    try:
        df = pd.read_csv(path, usecols=["date"])
        return pd.to_datetime(df["date"].iloc[-1]) if len(df) else None
    except Exception:
        return None


def fetch_all_bars(
    universe: pd.DataFrame, start_date: str, end_date: str, pause: float = 0.3, source: str = "tx"
) -> tuple[list[str], list[str]]:
    """逐只拉日线（断点续跑）。返回 (ok, failed)。"""
    BARS_DIR.mkdir(parents=True, exist_ok=True)
    end_ts = pd.to_datetime(end_date)
    start_ts = pd.to_datetime(start_date)
    ok: list[str] = []
    failed: list[str] = []
    for _, row in universe.iterrows():
        code = row["code"]
        path = BARS_DIR / f"{code}.csv"
        last = _last_date(path)
        if last is not None and last >= end_ts:
            ok.append(code)
            continue
        try:
            df = _fetch_one_bars(code, start_date, end_date, source=source)
            df = df[(df["date"] >= start_ts) & (df["date"] <= end_ts)].reset_index(drop=True)
            df.to_csv(path, index=False, encoding="utf-8")
            ok.append(code)
        except Exception as exc:
            print(f"警告: {code} {row['name']} 拉取失败（{exc}）", file=sys.stderr)
            failed.append(code)
        time.sleep(pause)
    return ok, failed


def fetch_benchmark() -> pd.DataFrame:
    """sh000300 指数日线（腾讯接口返回全部历史）。"""
    ak = _ak()

    def call(proxy):
        def fetch():
            return ak.stock_zh_index_daily_tx(symbol=BENCHMARK_SYMBOL)

        if proxy:
            with env_proxy(proxy):
                return fetch()
        return fetch()

    df = run_with_proxy_retry(call, get_proxy_pool())
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").reset_index(drop=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="拉取沪深300 历史数据")
    parser.add_argument("--years", type=float, default=3.0, help="回溯年数（默认 3）")
    parser.add_argument(
        "--source",
        choices=["tx", "em"],
        default="tx",
        help="个股日线源：tx=腾讯（与实盘一致，缺成交额/换手率）；em=东财（字段全，易被限流）",
    )
    parser.add_argument("--pause", type=float, default=0.3, help="批次间暂停秒数")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    bench = fetch_benchmark()
    bench.to_csv(BENCHMARK_FILE, index=False, encoding="utf-8")
    end_ts = bench["date"].max()
    end_date = end_ts.strftime("%Y%m%d")
    start_ts = end_ts - pd.Timedelta(days=int(args.years * 365.25))
    start_date = start_ts.strftime("%Y%m%d")
    print(f"区间: {start_date} -> {end_date}（基准 {BENCHMARK_FILE.name} {len(bench)} 根）")

    universe = fetch_universe()
    universe.to_csv(UNIVERSE_FILE, index=False, encoding="utf-8-sig")
    print(f"成分: {len(universe)} 只 -> {UNIVERSE_FILE}")

    ok, failed = fetch_all_bars(universe, start_date, end_date, pause=args.pause, source=args.source)
    print(f"日线（{args.source}）: 成功 {len(ok)}，失败 {len(failed)}")
    if failed:
        print(f"失败清单: {failed}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
