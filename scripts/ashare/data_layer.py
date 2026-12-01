"""A股数据层：股票名录、腾讯批量快照、akshare 日线缓存。

只负责数据获取与本地 CSV 缓存，不含任何筛选逻辑。
腾讯行情解析复用 scripts/a_share_quote.py。
"""

from __future__ import annotations

import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # scripts/
import a_share_quote as tq

CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "ashare"
SNAPSHOT_DIR = CACHE_DIR / "snapshot"
BARS_DIR = CACHE_DIR / "bars"
UNIVERSE_FILE = CACHE_DIR / "universe.csv"

TRADABLE_PREFIXES = ("000", "001", "002", "003", "300", "301", "600", "601", "603", "605", "688")


def is_tradable_a_share(code: str) -> bool:
    """沪深 A 股白名单；排除北交所(4/8/920)、B股(900/200)、CDR(689)。"""
    return len(code) == 6 and code.isdigit() and code.startswith(TRADABLE_PREFIXES)


def symbol_of(code: str) -> str:
    if not is_tradable_a_share(code):
        raise ValueError(f"非沪深 A 股代码: {code!r}")
    return f"sh{code}" if code.startswith(("6",)) else f"sz{code}"


def _fetch_universe() -> pd.DataFrame:
    try:
        import akshare as ak
    except ImportError:
        print("错误: 缺少依赖 akshare。安装: pip install akshare", file=sys.stderr)
        sys.exit(2)
    df = ak.stock_info_a_code_name()
    df["code"] = df["code"].astype(str).str.zfill(6)
    df = df[df["code"].map(is_tradable_a_share)][["code", "name"]].reset_index(drop=True)
    return df


def get_universe(refresh: bool = False) -> pd.DataFrame:
    if not refresh and UNIVERSE_FILE.exists():
        return pd.read_csv(UNIVERSE_FILE, dtype={"code": str})
    df = _fetch_universe()
    df["symbol"] = df["code"].map(symbol_of)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(UNIVERSE_FILE, index=False, encoding="utf-8-sig")
    return df


def _fetch_snapshot(symbols: list[str], batch: int = 80, pause: float = 0.15,
                    timeout: float = 10.0) -> pd.DataFrame:
    """腾讯批量行情全市场快照。批间 sleep 防限流，单批失败重试 3 次后跳过。"""
    quotes: list[dict] = []
    for i in range(0, len(symbols), batch):
        part = symbols[i : i + batch]
        url = tq.TENCENT_QUOTE_URL.format(symbols=",".join(part))
        for attempt in range(3):
            try:
                text = tq.http_get(url, timeout).decode("gbk", errors="replace")
                q, errors = tq.parse_tencent_response(text)
                quotes.extend(q)
                for e in errors:
                    print(f"警告: {e}", file=sys.stderr)
                break
            except OSError as exc:
                if attempt == 2:
                    print(f"警告: 批次 {part[0]}..{part[-1]} 跳过（{exc}）", file=sys.stderr)
                else:
                    time.sleep(2**attempt)
        time.sleep(pause)
    return pd.DataFrame(quotes)


def get_snapshot(refresh: bool = False) -> pd.DataFrame:
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    path = SNAPSHOT_DIR / f"snapshot_{datetime.now():%Y%m%d}.csv"
    if not refresh and path.exists():
        return pd.read_csv(path, dtype={"code": str})
    universe = get_universe()
    df = _fetch_snapshot(list(universe["symbol"]))
    if not df.empty:  # 全批次失败时不写缓存，避免空文件毒化全天
        df.to_csv(path, index=False, encoding="utf-8-sig")
    return df


BAR_RENAME = {"日期": "date", "开盘": "open", "收盘": "close", "最高": "high",
              "最低": "low", "成交量": "volume_lots", "成交额": "amount",
              "振幅": "amplitude_pct", "涨跌幅": "change_pct", "换手率": "turnover_rate"}
BAR_COLUMNS_EN = ["date", "open", "close", "high", "low", "volume_lots",
                  "amount", "amplitude_pct", "change_pct", "turnover_rate"]


def _fetch_bars_em(ak, code: str, start_date: str, end_date: str) -> pd.DataFrame:
    """东财源：指数退避重试 3 次；失败抛最后一次异常。"""
    for attempt in range(3):
        try:
            df = ak.stock_zh_a_hist(symbol=code, period="daily",
                                    start_date=start_date, end_date=end_date, adjust="qfq")
            break
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2**attempt)
    df = df.rename(columns=BAR_RENAME)
    df["date"] = pd.to_datetime(df["date"])
    return df[BAR_COLUMNS_EN]


def _fetch_bars_tx(ak, code: str, start_date: str, end_date: str) -> pd.DataFrame:
    """腾讯源：指数退避重试 3 次；失败抛最后一次异常。

    腾讯返回 amount 实为成交量（手）→ volume_lots；成交额/振幅/涨跌幅/换手率补 NaN。
    """
    symbol = symbol_of(code)
    for attempt in range(3):
        try:
            df = ak.stock_zh_a_hist_tx(symbol=symbol, start_date=start_date,
                                       end_date=end_date, adjust="qfq")
            break
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2**attempt)
    df = df.rename(columns={"amount": "volume_lots"})
    df["date"] = pd.to_datetime(df["date"])
    for col in BAR_COLUMNS_EN:  # 东财有而腾讯缺的列补 NaN，保证输出列恒定
        if col not in df.columns:
            df[col] = float("nan")
    return df[BAR_COLUMNS_EN]


def _fetch_bars(code: str, start_date: str, end_date: str,
                source: str = "auto") -> pd.DataFrame:
    """拉单票前复权日线。source: em=东财 / tx=腾讯 / auto=东财失败自动切腾讯。"""
    try:
        import akshare as ak
    except ImportError:
        print("错误: 缺少依赖 akshare。安装: pip install akshare", file=sys.stderr)
        sys.exit(2)
    if source == "em":
        return _fetch_bars_em(ak, code, start_date, end_date)
    if source == "tx":
        return _fetch_bars_tx(ak, code, start_date, end_date)
    if source != "auto":
        raise ValueError(f"未知数据源: {source!r}（可选 auto/em/tx）")
    try:
        return _fetch_bars_em(ak, code, start_date, end_date)
    except Exception as em_exc:
        print(f"警告: {code} 东财日线失败（{em_exc}），切换腾讯源", file=sys.stderr)
        return _fetch_bars_tx(ak, code, start_date, end_date)


def _today() -> str:
    return datetime.now().strftime("%Y%m%d")


def get_daily_bars(code: str, days: int = 300, source: str = "auto") -> pd.DataFrame:
    BARS_DIR.mkdir(parents=True, exist_ok=True)
    path = BARS_DIR / f"{code}.csv"
    today = _today()
    try:
        if path.exists():
            cached = pd.read_csv(path, parse_dates=["date"])
            last = cached["date"].max()
            start = (last + pd.Timedelta(days=1)).strftime("%Y%m%d")
            if start <= today:
                new = _fetch_bars(code, start, today, source=source)
                cached = (pd.concat([cached, new]).drop_duplicates("date")
                          .sort_values("date").tail(days))
                cached.to_csv(path, index=False)
            return cached.tail(days).reset_index(drop=True)
        # 首拉只取约 550 个自然日（约 380 个交易日），足够 tail(300) 窗口
        start = (pd.Timestamp.now() - pd.Timedelta(days=550)).strftime("%Y%m%d")
        df = _fetch_bars(code, start, today, source=source).sort_values("date").tail(days)
        if not df.empty:  # 空不写缓存，停牌/新股/无效代码下次运行可自愈
            df.to_csv(path, index=False)
        return df.reset_index(drop=True)
    except Exception as exc:
        print(f"警告: {code} 日线获取失败（{exc}），跳过", file=sys.stderr)
        return pd.DataFrame(columns=BAR_COLUMNS_EN)


def update_bars_cache(codes: list[str], days: int = 300, pause: float = 0.3,
                      source: str = "auto") -> dict:
    ok, failed = 0, []
    for code in codes:
        df = get_daily_bars(code, days, source=source)
        if df.empty:
            failed.append(code)
        else:
            ok += 1
        time.sleep(pause)
    return {"ok": ok, "failed": failed}
