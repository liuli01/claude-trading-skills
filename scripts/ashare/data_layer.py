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
