"""指数日线数据加载：腾讯主源 + 东财兜底，本地 CSV 缓存。

- 腾讯 ak.stock_zh_index_daily_tx：全量历史（23s/指数），实测稳定
- 东财 ak.stock_zh_index_daily_em：兜底（今日实测拒连，保留接口）
- 缓存：data/ashare/index_bars/<symbol>.csv，同日复用；--refresh 强制刷新
- 量能比较只在同源序列内自洽；换源时整列重拉，不混源
"""

from __future__ import annotations

import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

CACHE_DIR = Path(__file__).resolve().parents[3] / "data" / "ashare" / "index_bars"
BAR_COLUMNS = ["date", "open", "close", "high", "low", "volume"]


def normalize_index_bars(raw: pd.DataFrame, source: str) -> pd.DataFrame:
    """归一化为 date/open/close/high/low/volume，升序去重。"""
    df = raw.rename(columns={"amount": "volume"} if source == "tx" else {})
    df = df[[c for c in BAR_COLUMNS if c in df.columns]].copy()
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    return df.drop_duplicates("date").sort_values("date").reset_index(drop=True)[BAR_COLUMNS]


def _fetch_index_bars(symbol: str, source: str = "auto") -> tuple[pd.DataFrame, str]:
    """拉指数日线全量历史。返回 (归一化df, 实际源)。"""
    try:
        import akshare as ak
    except ImportError:
        print(
            "错误: 缺少依赖 akshare。安装: pip install -r skills/ashare-market-gate/requirements.txt",
            file=sys.stderr,
        )
        sys.exit(2)

    def _tx():
        for attempt in range(3):
            try:
                return normalize_index_bars(ak.stock_zh_index_daily_tx(symbol=symbol), "tx")
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(2**attempt)

    def _em():
        for attempt in range(3):
            try:
                return normalize_index_bars(ak.stock_zh_index_daily_em(symbol=symbol), "em")
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(2**attempt)

    if source == "tx":
        return _tx(), "tx"
    if source == "em":
        return _em(), "em"
    if source != "auto":
        raise ValueError(f"未知数据源: {source!r}（可选 auto/tx/em）")
    try:
        return _tx(), "tx"
    except Exception as tx_exc:
        print(f"警告: {symbol} 腾讯指数日线失败（{tx_exc}），切换东财源", file=sys.stderr)
        return _em(), "em"


def get_index_bars(
    symbol: str, days: int = 400, refresh: bool = False, source: str = "auto"
) -> pd.DataFrame:
    """获取指数日线（带缓存）。失败返回空 DataFrame 并打印警告，不抛异常。"""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / f"{symbol}.csv"
    today = datetime.now().strftime("%Y-%m-%d")
    if not refresh and path.exists():
        cached = pd.read_csv(path, dtype={"date": str})
        if not cached.empty and cached["date"].max() >= _last_cacheable_date(today):
            return cached.tail(days).reset_index(drop=True)
    try:
        df, _used = _fetch_index_bars(symbol, source=source)
    except Exception as exc:
        print(f"警告: {symbol} 指数日线获取失败（{exc}）", file=sys.stderr)
        return pd.DataFrame(columns=BAR_COLUMNS)
    if not df.empty:
        df.tail(days * 2).to_csv(path, index=False)  # 缓存留两倍窗口防参数调大
    return df.tail(days).reset_index(drop=True)


def _last_cacheable_date(today: str) -> str:
    """缓存可用条件：最后一根是今天（盘中含当日实时bar）或上一交易日。

    简化处理：缓存日期 >= 今天 视为最新；否则重拉。盘中/收盘后重拉均可接受，
    收盘信号以最近完整交易日为准由引擎层保证。
    """
    return today
